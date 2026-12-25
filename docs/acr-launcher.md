# ACR Daily beside ACR Launcher

[ACR Launcher](https://github.com/VictorLab75/AssettoCorsaRally-Launcher) merges the mods' tables too. What the two apps
agreed on (25 Dec 2026); the code: `client/acr_daily/stagelist.py`, `carlist.py`, `rebuild.py`, `modinstall.py`.

## The lists

| Container | Whose | Order |
|---|---|---|
| `AcrLauncherTables_998_P`, directly in `~mods` | ACR Launcher: the stages in its folders, while ACR Daily is installed | under ours |
| `zz_acrdaily_stagelist_999_P` | ACR Daily: every stage | loads last for stages |
| `zz_acrdaily_carlist_9000_P` | ACR Daily: every car, with two car mods or more | loads last for cars |
| `pakchunk99-Tables_Stagegen_9999_P` | ACR Remixer: a copy of our list with its own stages | over ours |

- ACR Launcher never reads the last three, nor counts them for its own number.
- ACR Daily reads any `AcrLauncherTables_*_P` as one more stage set. It is never parked, nor taken for Sando Rally's list.
  Its rows only add to the other sets', and only while every stage it adds is in the game: otherwise none of them is read.
- ACR Daily also reads the mods in the folders of `~mods`.

- A remixed or licence stage (`pakchunk99-SG...`) switched off or on in ACR Launcher: ACR Remixer's menu tables are made
  again without it, or with it, by the command below and by the app itself.

## `ACR-Daily.exe --rebuild-lists`

Makes both lists right for the mods in the game now, with no window, then ends. Under a second when nothing changed, else
about a minute. Wait for it, then start the game.

| Exit code | |
|---|---|
| 0 | the lists are right (made again, or nothing to do) |
| 1 | they couldn't be made: none of ours is left for those mods. Why: `%APPDATA%\ACR Daily\logs\stagelist.log` |
| 2 | the game is running: nothing done |
| 3 | ACR Daily is open and busy, or didn't answer |
| 4 | the game wasn't found |

With ACR Daily open, the open one makes them, and the command waits for it.

`%APPDATA%\ACR Daily\app.json` says where the program is: `{"exe": "...", "version": "...", "rebuildLists": "--rebuild-lists"}`,
written at each start. **Without that file or `rebuildLists` in it, don't run the command**: an older ACR Daily doesn't know
it and opens its window.

## UE4SS

ACR Daily adds its own line to `ue4ss\Mods\mods.txt` and leaves every other line. When its game mod is taken out while other
mods are in the list, UE4SS stays.
