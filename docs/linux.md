# Linux

Assetto Corsa Rally runs on Linux through Proton, and ACR Daily runs next to it: in the game's own Proton prefix, where it
sees the game as on Windows. This is a first version. It was tested with the real game on one PC (Arch Linux, Proton
Experimental), so [tell us](https://acrdaily.com/report) how it goes.

## Installing

1. Start the game once from Steam, so its prefix exists, and close it.
2. Install [protontricks](https://github.com/Matoking/protontricks).
3. Download ACR Daily, unzip it, and run in a terminal:

   ```sh
   protontricks-launch --appid 3917090 "/path/to/ACR-Daily-Setup.exe"
   ```

4. The app may not open by itself after installing. Open it with the command below.
5. Sign in. The sign-in page opens in your browser.

To open the app:

```sh
protontricks-launch --appid 3917090 "<library>/steamapps/compatdata/3917090/pfx/drive_c/users/steamuser/AppData/Local/Programs/ACR Daily/ACR-Daily.exe"
```

`<library>` is the Steam library the game is in, often `~/.local/share/Steam`.

## Playing

Press **PLAY** in the app. It asks Steam for the game and closes, and the game opens it again. The app closes by itself a
moment after the game does. Once the app has run, starting the game from Steam opens the app too.

Sometimes DRIVE has to close the game and start it again. If the game doesn't come back by itself, press PLAY in Steam within
ten minutes: your set-up is ready in it.

**Don't start the game from Steam while the app is open.** Proton starts a game only when nothing else runs in its prefix, so
the game would wait until you close ACR Daily.

## ACR Launcher

[ACR Launcher](acr-launcher.md) has a Linux version of its own since 0.1.21. Take `AcrLauncher-Linux-<version>.tar.gz` from
[its releases](https://github.com/VictorLab75/AssettoCorsaRally-Launcher/releases), unpack it in your home folder and run `AcrLauncher`;
the README in it says the rest. Its maker says it has had little testing, and that wheels and pedals, voice pacenotes and Car Studio
aren't in it yet.

- It runs outside Proton, so it can stay open while you play.
- The **ACR LAUNCHER** tile opens its download page: ACR Daily can't see where you unpacked it, so open it from its folder.
- After putting mods in or out, start the game with **PLAY** in ACR Daily: it can't add them to the game's stages while the game runs.
- Its Windows version runs in the game's Proton prefix too, and the tile opens it if it is there. Then close it before you play: the
  game doesn't start while it is open (ACR Daily reminds you).

## If ACR DAILY isn't in the game

The app tells Wine to load the game mod by itself. If the tile is still missing from MULTIPLAYER, set this in Steam under the
game's Properties › Launch options:

```sh
WINEDLLOVERRIDES="dwmapi=n,b" %command%
```

## Not tested

The tools some community stages are built with, and VR.

## How it works

What differs is in `client/acr_daily/proton.py` and `keeper.py`, which do nothing on Windows:

- the game's folder is found from the prefix (`steamapps/compatdata/3917090/pfx` is beside `steamapps/common`) and from
  Steam's `libraryfolders.vdf`, whose Linux paths become `Z:\...`;
- a registry value for `acr.exe` makes Wine load the game folder's own `dwmapi.dll` (UE4SS);
- the app writes where it is to `proton-start.txt`, and the mod (`appui.lua`) starts it from there with `--with-game`;
- opened with `protontricks-launch`, the first `ACR-Daily.exe` only opens the app and waits for it, an update's installer
  and the new version to end (`keeper.py`): protontricks stops everything else then.
