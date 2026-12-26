# The aids test (GitHub #191)

A tester's mod, never shipped with the app. It answers one thing before the feature is built: if the player's own ABS and traction control are
switched off in the game's options **before** a stage loads, does the car really drive without them, on SS1 and on SS2?

Why it needs asking: switched off on the start line, in the race's copy of them, the game says off everywhere and the car keeps them (29 Nov 2026,
`aids_to_force` in `client/acr_daily/app.py`). The options are `AcrPlayerProfile.PlayerData.GameOptions.DrivingAids`, from the game's type list
(`client/acr_daily/mappings`); nothing of ours has written them yet.

- **For the tester:** `READ ME FIRST.txt` and the folder `ACRDailyAidsTest`, zipped together.
- **What it does:** both aids on for a first drive, both off for the next, then the driver's own back. What was found is kept on disk before anything
  is changed, so a crash loses nothing. It writes the options in the main menu only.
- **How it is judged:** by the wheels, not by what the game says. Without ABS a front wheel stops under hard braking.
  `python tools/aids_test/read_result.py aids-test-result.txt`
- **Tried in** a made-up game (`test_aids.py`, needs `lupa`), not in the real one.
