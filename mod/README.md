# The ACR Daily game mod (UE4SS)

A Lua mod for [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) that runs inside Assetto Corsa Rally. The app installs and
updates it by itself; nothing here needs to be done by hand. It does what only code inside the game can do:

- draws ACR DAILY's pages, and adds the ACR DAILY tile to the game's MULTIPLAYER menu;
- draws the in-game displays (the strip under the game's timer, the split board, the ticks, the ranked start board,
  the after-run cards) with the game's own widgets and font, in VR too;
- sets up a Rally Weekend in the running game when you press DRIVE or CONTINUE, so the game doesn't restart;
- reads the game mode, the race settings, the driving aids and the camera, and switches off what an event forbids;
- puts the other drivers on your stage in the game as real cars (ghost cars), and runs WATCH's cameras and sound;
- makes the game's NEXT STAGE save on the results screen, so a crash there doesn't lose the stage's car;
- records the car's damage on the stage and at the finish line, applies tyres, liveries and setups, and switches the
  game's own co-driver off for CODRIVER.

How the app and the mod talk (small text files in `%APPDATA%\ACR Daily`) is described in
[docs/ingame-app.md](../docs/ingame-app.md).

## The scripts

| File | What |
|---|---|
| `main.lua` | The entry point: ghost cars, the camera line (`ingame-camera.txt`), the game mode, settings and aids, WATCH's cameras, the cockpit lock, the game's co-driver. Runs the others. |
| `appui.lua` | ACR DAILY's pages and tile, input from the keyboard, wheel and pad, and the flag that says ACR DAILY took the game to this stage. |
| `drive.lua` | DRIVE and CONTINUE in the running game, service park budgets, tyres, liveries, the car at the finish line. |
| `aids.lua` | The driver's own Driving Assists held as an event asks (no ABS, no traction control, the Complete start), and put back after it. |
| `hud.lua`, `hudkit.lua` | The in-game displays and the widget building blocks they share with the pages. |
| `stopsave.lua` | The NEXT STAGE save on the results screen, through the game's own functions (found by their bytes; a game update that changes them switches this off, nothing else). |
| `wheels.lua` | Where each car's wheels sit at rest, measured in the game for every car, for ghost cars whose physics is off. |
| `appfile.lua` | The app's files as the scripts read them: by a thread of `acrnative.dll`, so the game never waits for a file. Without that DLL, read on the game's thread. |
| `acrnative.dll` | A small native helper the Lua loads for `stopsave.lua`, `freecam.lua` and `appfile.lua`. Source and build: [native/README.md](native/README.md). |

## Install

The app puts UE4SS and this mod into the game's `acr\Binaries\Win64` folder the first time it runs
(`client/acr_daily/modinstall.py`). UE4SS comes from `ue4ss/UE4SS_v3.0.1-1208-g6f8dc3cc.zip` (the experimental build
for Unreal 5.4, MIT licence), checked against its SHA-256; the mod's files come inside the app. If you already have
UE4SS, only this mod and its line in `mods.txt` are added; the other mods in that list always stay. Windows won't replace a DLL the game is using, so some steps
wait until the game is closed.

By hand (Windows, Steam):

1. Unzip `ue4ss/UE4SS_v3.0.1-1208-g6f8dc3cc.zip` into
   `...\steamapps\common\Assetto Corsa Rally\acr\Binaries\Win64\` (`dwmapi.dll` and the `ue4ss` folder next to
   `acr.exe`).
2. Copy `ACRDailyGhosts` into `Win64\ue4ss\Mods\` and set `ue4ss\Mods\mods.txt` to start only it:

   ```
   CheatManagerEnablerMod : 0
   ConsoleCommandsMod : 0
   ConsoleEnablerMod : 0
   SplitScreenMod : 0
   LineTraceMod : 0
   BPML_GenericFunctions : 0
   BPModLoaderMod : 0
   ACRDailyGhosts : 1
   Keybinds : 0
   ```

To remove it: delete `dwmapi.dll` and the `ue4ss` folder from `Win64`.

The mod changes nothing in the game's files. The game has no anti-cheat (only Epic's online services library), but its
online features may not like a modded game.

## Ghost cars

The app writes where the other drivers are to `ingame-ghosts.txt` about 60 times a second, each with its car model,
pose, speed and the moment the pose is for. The mod spawns that car (the game's own class of it, loaded once) with its
physics and collisions off, so there's nothing to hit, and moves it every frame: from where the app said it was, at the
speed it was going, easing out any small difference when the next pose arrives instead of jumping. So the cars move
smoothly at any frame rate, and the game knows how they move (motion blur, TAA, DLSS and frame generation all work).
The app plays each driver back slightly in the past, along a smooth curve through their positions
(`client/acr_daily/livelink.py`, `ghostui.py`).

- A car without physics never turns its own wheels, so the mod sets them each frame where that car's wheels sit at
  rest (`wheels.lua`). The same car as yours seats its crew like yours; another car's crew is hidden.
- Each ghost is trimmed as it appears (its own update, sound, dust and smoke, damage, crew animations and most of its
  models' updates stopped; lights and suspension go on), its crew and interior drawn only within 40 m, and the app sends
  the nearest 10 at most. Measured with 10 cars moving in front of you: the game thread went from 22.9 ms a frame to
  8.4 ms (4.5 ms without them).
- Making a ghost car costs about 45 ms, a visible hitch. Ghosts that leave are hidden and kept for two minutes for the
  next car of their model, and while you wait at the start, the models of the drivers on the stage are made ahead.
- Close to your car, a ghost turns see-through (SETTINGS can turn that off if it costs frames).
- The relay sends each driver only the 12 nearest within 600 m in full and the rest once a second (see
  [live/README.md](../live/README.md)).

## Working on it

- While `%APPDATA%\ACR Daily\app-dev.on` exists, `appui.lua` reloads itself when it changes, without restarting the
  game; `hud-dev.on` does the same for `hud.lua` and `hudkit.lua`. `ghost-trace.on` logs every ghost car's position
  each frame to `ghost-trace.txt`.
- Keep UE4SS's own hot reload off (`EnableHotReloadSystem = 0`): it left stale callbacks that crashed the game.
- Everything the mod logs goes to UE4SS's log, `Win64\ue4ss\UE4SS.log`. The app attaches its end to diagnostics
  reports.

## Things learned the hard way

- A ghost's dash screen (its `GaugeComponent`) is stopped when it appears: while one ticked, your own car's gear screen
  on the dash went black.
- Never switch a ghost car's input off (`SetInputEnabled(false)`): the cars share one input set-up, and it switched off
  your own car's throttle and steering.
- The files the app and the mod share are kept open for good and overwritten in place, with each update's number on
  every line, so a half-written one is skipped. Opening a file that was just changed costs several milliseconds each
  time (Windows' virus check): the game thread went from 5 to 10 ms a frame with 60 updates a second before this.
- Never read or open a file on the game's thread while the car drives, not even one kept open: Windows held a read up for
  3 seconds on one PC, and the game with it (issue #201). Read it through `appfile.lua`.
- UE4SS's `UEHelpers.GetPlayerController()` and `GetWorld()` walk every object of the engine on every call. The mod
  called them several times a frame, ghost cars off too. `main.lua` (`MINE`) puts its own in their
  place, which asks the game's `LocalPlayer`; keep every other `FindAllOf` off the frames of a stage.
- Your car's `GetVelocity()` says 0 at any speed: whether it drives is told by where it is (`SLOW.at`).
- More in [docs/ingame-app.md](../docs/ingame-app.md#drive-without-restarting-the-game).
