// ACR Remixer versions the apps may fetch without an update of their own (the user, 13 Dec 2026: "the newest app version
// makes use of the newest version of acr remixer right? This need to get updated automatically without the user
// worrying"). An app knows the versions built into it (client remix.VERSIONS); a new remixer used to reach players only
// with a new app, and one who said no to the update stayed on the old one. GET /api/remixers lists ACR DAILY's own
// builds (remixer/ in the repository, .github/workflows/remixer.yml: one GitHub release each, never rebuilt) with their
// size and SHA-256, and the one to put stages in with (installer). The app adds the ones it hasn't (only from this
// repository's remixer releases, each checked by its size and SHA-256 as it downloads: client remix.learn), names them in
// X-ACR-Remixers, and the server's picks (licences.js buildFor) take the newest it then has.
// A new remixer: its release made, its line added here, the server deployed. Nothing else.

export const RELEASES = 'https://github.com/khanhonthetrack/acr-daily/releases/download/remixer-v';

/** version -> [size, sha256] of its stagegen-backend.exe (GitHub's own digest of the release asset). Newest last. */
export const BUILDS = {
  // (the older ones are gone, 29 Dec 2026: every app from MIN_APP_VERSION on, 0.2.35, has this one built in)
  '0.4.5-acrd.19': [58314881, '8eef809644866e370b454ce6af2e51e3e78f4339b72d0b0a5071ea3f00438b7f'],
};

/** The one an app puts stages into the game with, and takes them out (client remix.INSTALLER): the newest. */
export const INSTALLER = Object.keys(BUILDS).at(-1);

/** GET /api/remixers: {installer, versions: {version: {url, size, sha256, bare}}}. */
export function remixersOut() {
  return {
    installer: INSTALLER,
    versions: Object.fromEntries(Object.entries(BUILDS).map(([v, [size, sha256]]) =>
      [v, { url: `${RELEASES}${v}/stagegen-backend.exe`, size, sha256, bare: true }])),
  };
}
