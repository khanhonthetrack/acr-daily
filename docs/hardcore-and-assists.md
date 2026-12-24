# Event settings, Hardcore Mode, driving aids and the camera

How ACR Daily makes sure a run is driven with the settings its event asks for. The rules as a driver sees them are in
[rules.md](rules.md); this page is the reference behind them.

## What an event can ask for

| Setting | Values | Where it's set |
|---|---|---|
| Penalties | light, realistic | the event's rules |
| Manual respawn | on, off | |
| Damage | on (with an intensity: light, severe, realistic), off | |
| Wear, mechanical failures | off, light, severe, realistic | |
| Hardcore Mode | on, off | the game's own: it locks damage, wear, failures and penalties at realistic |
| Driving aids | each driver's choice, or none | none means no ABS and no traction control; the starting handbrake assist stays allowed |
| Camera | each driver's choice, or cockpit only | cockpit means the two interior views (dashboard, and cockpit with the wheel) |

The fixed modes use: dailies and time trials light penalties, respawn on, light damage and wear, no failures; the
CODRIVER daily Hardcore with respawn allowed; career events
Hardcore with no respawn. Server side: `DEFAULT_RULES` and `checkEvent` in `server/src/leagues.js`, `WEEKEND_RULES`
in `weekend.js`, `COPILOT_RULES` in `copilot.js`, `CAREER_RULES` in `careerdata.js`.

## How it's applied

**DRIVE and CONTINUE set the game to the event's settings**, in the running game (`drive.lua` writes them on the race
event and reads them back) or in the save when the game has to be restarted (`client/acr_daily/rallyweekend.py`).
For an event without aids, the mod also switches ABS and traction control off on the start line through the game's own
`OnRep_DrivingAids()`. For a cockpit-only event, the mod hooks the game's camera cycling and keeps only the two interior
views selectable while driving.

**On the start line** the app compares what the game runs with what the event asks: the mode, the race settings, the
aids and, for a cockpit-only event, the camera. Anything wrong is listed in red, and the run won't count until it's
fixed (`app.settings_changed`, `leagues.aids_broken`). For a stage of an event after SS1, the entry ends instead, as
the event can't be restarted.

**During the stage** the same values are read twice a second. Any change is a DNF (`app._watch_run`,
`judge.disqualify`), and the start line says so beforehand.

On a cockpit-only event the mod has to be running for the camera to be read. A few seconds of silence are no DNF (the
game hanging or crashing stops the mod too): the stage has to be driven 30 seconds of its own clock without it, all its
silences added up (`app._mod_gone`).

An event is only driven in its own Rally Weekend. The same stage in Free Practice, a Single Rally Stage, Time Attack or a
championship, with the app still following the event, is not the event's run: it doesn't count and nothing ends
(`leagueui._league_other_mode`).

**Without the mod** (not installed yet, or UE4SS broken by a game update) none of this can be read live. The game's
save shows the settings once the stage is over, and that check still applies.

## What the mod reads

Everything comes from the race event the game makes for the loaded stage (`main.lua`), written on the camera line
(`ingame-camera.txt`) twice a second:

| Line | What | Source |
|---|---|---|
| `M <mode>` | The game mode: `weekend`, `single`, `practice`, `timeattack`, `championship`, `other`, or `none` in the menus. Only `weekend` counts for dailies, time trials and events. | The race event's class: `BC_RaceEventRally_C` with a `RaceEventRaceSettingsRallyWeekendComponent` is a Rally Weekend, `BC_RaceEventSingleEvent_C` a Single Rally Stage, and so on. |
| `S <rdcwfpht>` | One digit each: manual respawn, damage on, collisions, wear, failures, penalties, Hardcore, tyre damage. A daily reads `S 11110102`. | The race event's settings component (`RaceEventRaceSettingsComponent`). |
| `A <gatbc>` | The player's aids as the race applied them: gearbox, ABS, TC, starting handbrake assist, clutch. | The player's `RaceParticipantDataComponent.DrivingAids` (the participant whose id is the player state's). |
| `V <atgc>` | The aids as the car's dash shows them: ABS, TC, gearbox, clutch. They can be switched in the car during a stage. | The race UI's view model (`ViewmodelRace`). |
| `K <ok><id>` | For a cockpit-only event: whether the camera is allowed, and which one. | `CarPlayerCameraManager:GetCurrentCamera()`. |
| `C <1/0>` | The game's own co-driver off or on (CODRIVER). | |

The settings fields (base class `RaceEventRaceSettingsComponent`):

| Field | Values |
|---|---|
| `RaceOptions.CarDamage.bDamagesEnabled`, `.bGraphicalDamages` | bool |
| `RaceOptions.CarDamage.Collisions`, `.Wear`, `.MechanicalFailures` | 0 off, 1 light, 2 severe, 3 realistic |
| `RaceOptions.TyreManagement.TyresDamage` | 0 off, 1 light, 2 realistic, 3 severe; `.bTyresConsumption` bool |
| `RaceOptions.Respawn.ManualRespawn` | 0 off, 1 full, 2 realistic |
| `RaceOptions.FuelManagement.bFuelConsumption` | bool |
| `HardCoreOptions.bHardCore` | bool |
| `RacePenaltyOptions.RacePenalty` | 0 off, 1 light, 2 realistic |

The aids (`DrivingAidsOptions`): `Transmission` (0 manual, 1 automatic), `bABSEnabled`, `bTCSEnabled`,
`bHandbrakeStartingHelp`, `bAutomaticClutch`, `CarIgnition` (0 manual, 1 automatic),
`StartSequenceOptions.StartSequenceType` (0 quick, 1 complete), `bGearDownProtection`. They're the player's own
settings, copied into the race when it starts. Writing the fields and calling `OnRep_DrivingAids()` applies them at
once: the car's dash shows the change.

The car's damage multipliers (`CarDamageComponent`: `DamageCollisionsMultiplier`, `DamageWearMultiplier`,
`DamageMechanicalFailuresMultiplier`; light is 0.5, off 0.0) are made from the race's settings when the car is made. A
change to the race's settings on the start line doesn't reach an existing car, which is why the app checks the settings
rather than rewriting them there.

## In the save

The Rally Weekend component of the game's save (`rallyweekend.py`, offsets from its size field) holds the respawn,
damage, intensity, wear, failures and penalty settings, and **byte 67 is Hardcore Mode**. The game writes the save at
CONFIRM AND START RALLY, after each stage and when it exits, not when you leave the settings pages. Turning Hardcore
Mode on in the menu locks damage, wear, failures and penalties at realistic and writes those values too.

The driving aids are not part of a rally: they're the player's own settings, one set for every mode, in the save's
game data after the culture string. From the end of the second string after it, a 331-byte block holds:

| Offset | Type | Setting | Values |
|---|---|---|---|
| 229 | u8 | transmission | 0 manual, 1 automatic |
| 230 | int32 | ABS | 0 off, 1 on |
| 234 | int32 | traction control | 0 off, 1 on |
| 238 | int32 | starting handbrake assist | 0 off, 1 on |
| 242 | int32 | clutch | 0 manual, 1 automatic |
| 246 | u8 | engine starter | 0 manual, 1 automatic |
| 247 | u8 | start sequence | 0 quick, 1 complete |
| 248 | u8 | unwanted downshift protection | 0 off, 1 on |

The app doesn't use this block (the mod reads the aids live instead); it's kept here because it was mapped. The
telemetry's own aid fields (the ACC-style `tc`, `abs` and `autoShifterOn` in the physics and graphics pages) stay at 0
whatever the aids are.
