# Releasing the app

The exe players download is built by GitHub Actions from a tagged commit (`.github/workflows/release.yml`), with a
signed build attestation, so anyone can check it came from the public code:

```
gh attestation verify ACR-Daily-0.2.17.zip --repo khanhonthetrack/acr-daily
```

## A release

1. **Bump the version** in `client/acr_daily/__init__.py` and, in the same commit, add that version's entry at the top
   of `server/src/changelog.js`: a `title` (the headline, 70 characters at most), a `photo` (a key of
   `client/acr_daily/photos/photos.json`; a new photo goes there with its author and licence) and 2 to 12 short lines,
   each tagged `NEW(N_("..."))`, `BETTER(...)`, `FIX(...)` or `NOTE(...)`. Write for drivers: what they'll notice, one
   plain line each. **No entry, no release**: the server's tests (`server/test/changelog.test.mjs`) and the workflow
   both stop without one. Translate the lines (see [translations.md](translations.md)).
2. **Tag and push**: `git tag v<version>` and `git push origin v<version>`. Or run Actions › release › Run workflow on
   main, which releases the version in `__init__.py` and makes the tag. The workflow runs the tests, builds the app,
   signs it if the signing secrets are set, builds the installer, and publishes the GitHub release with checksums, the
   attestation and the changelog entry as its notes.
3. **Deploy the server first** if the release needs server changes (with their migrations), then set
   `LATEST_VERSION` in `server/wrangler.toml` and deploy again. The website's download moves to the new release, every
   app shows its UPDATE button, and within 10 minutes the bot posts the version's notes in Discord's #changelog. After
   updating, each app shows its WHAT'S NEW screen with every version the driver skipped.
4. **Make it required** if older apps judge runs differently: set `MIN_APP_VERSION` to the new version and
   `MIN_APP_FROM` to the first daily it applies to, usually tomorrow, so a day already under way keeps its apps. The
   rule it takes the place of moves to `MIN_APP_BEFORE` and `MIN_APP_BEFORE_FROM`, so the days before keep it. From
   then the server refuses older apps' runs, live positions and routes (HTTP 426), and they show their UPDATE bar.

What a release contains:

| File | For |
|---|---|
| `ACR-Daily-<version>.zip` | The website's download: `ACR-Daily-Setup.exe` and a README (`SITE_DOWNLOAD_URL`). |
| `ACR-Daily-Setup.exe` | The installer, which installed apps also use to update themselves. |
| `ACR-Daily.exe` | The one-file exe, for older apps that update by swapping their exe (`DOWNLOAD_URL`). |
| `.sha256` files | A checksum for each. |
| The UE4SS zip | The pinned UE4SS build the app installs into the game. |

More on the installer and antivirus warnings: [installer.md](installer.md).

## Test builds

Every change to the app merged into main (`client/`, `mod/` or the release workflow) runs
`.github/workflows/dev.yml`, which builds a prerelease numbered after the release that's out: with 0.2.17 out, 0.2.17.1,
0.2.17.2 and so on. The number is written for that build only; main keeps the next version.

- A tester installs one test build once from its release page. From then on their app finds the newest test build on
  GitHub and offers it on its UPDATE bar, and the release itself once `LATEST_VERSION` passes them. Nobody else is
  offered test builds.
- A test build's WHAT'S NEW shows the changelog entry of the release it leads to, under the test build's own number.
- Test builds use the live server, so deploy the server (with its migrations) when a change needs it.
- Run one by hand with Actions › release › Run workflow with *test* ticked (any branch), or Actions › dev build.
  Actions › delete test build removes one and its tag; releases are never deleted there.

## Other releases in this repository

- **ACR Remixer** builds, tagged `remixer-v<version>`, from `.github/workflows/remixer.yml`. See [remix.md](remix.md).
- **Commentary packs**, attached to the `commentary-packs` prerelease. See [watch.md](watch.md#how-its-made).
- **Community packages** such as London, tagged per item (`acrdaily-london`). See
  [community-content.md](community-content.md).

## Trying a build on your own PC

`client\build.bat https://your-server.workers.dev` makes `client\dist\ACR-Daily.exe` with that server baked in.
`client\build_folder.bat` and `client\installer.iss` (Inno Setup) make the installed version.
