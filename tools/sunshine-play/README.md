# ACR Daily PLAY (for Sunshine + Moonlight)

One app to start from Moonlight: it opens ACR Daily (when it isn't open yet), then starts Assetto Corsa Rally
through Steam, like PLAY in ACR Daily's window. It keeps running while the game runs, so the stream ends when
the game is closed.

- ACR Daily already open: left as it is. The game already running: brought to the front.
- ACR Daily is started outside Sunshine's job when Windows allows it, so Moonlight's "Quit" ends the stream but
  not ACR Daily (it still sends results).
- If ACR Daily closes and starts the game again by itself, a gap of up to 30 s doesn't end the stream.
- What it did: `%LOCALAPPDATA%\ACR Daily PLAY\play.log`.

## Build

```powershell
.\tools\sunshine-play\build.ps1
```

Makes `ACR Daily PLAY.exe` here, with the C# compiler that comes with Windows (nothing to install).

## In Sunshine

Sunshine's page (https://localhost:47990) > Applications > Add New:

- Application Name: `ACR Daily`
- Command: the full path to `ACR Daily PLAY.exe`, in quotes
- Detached Commands: none
- Image: optional (`client/acr_daily/icon.ico` won't do: Sunshine wants a PNG)

Options: `--app "<path to ACR-Daily.exe>"` when ACR Daily isn't installed in `%LOCALAPPDATA%\Programs\ACR Daily`;
`--no-wait` to start both and quit at once (the stream then doesn't follow the game).
