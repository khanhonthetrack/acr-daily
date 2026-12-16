// ACR Remixer versions the apps may fetch without an update of their own (the user, 13 Dec 2026: "the newest app version
// makes use of the newest version of acr remixer right? This need to get updated automatically without the user
// worrying"). An app knows the versions built into it (client remix.VERSIONS); a new remixer used to reach players only
// with a new app, and one who said no to the update stayed on the old one. GET /api/remixers lists ACR DAILY's own
// builds (remixer/ in the repository, .github/workflows/remixer.yml: one GitHub release each, never rebuilt) with their
// size and SHA-256, and the one to put stages in with (installer). The app adds the ones it hasn't (only from this
// repository's remixer releases, each checked by its size and SHA-256 as it downloads: client remix.learn), names them in
// X-ACR-Remixers, and the server's picks (licences.js buildFor, remixstages.js remixerOf) take the newest it then has.
// A new remixer: its release made, its line added here, the server deployed. Nothing else.

export const RELEASES = 'https://github.com/khanhonthetrack/acr-daily/releases/download/remixer-v';

/** version -> [size, sha256] of its stagegen-backend.exe (GitHub's own digest of the release asset). Newest last. */
export const BUILDS = {
  '0.4.5-acrd.1': [58232737, '38aad9a95854e6b85cc69ae5bc279e2b4dcfac3cc05da617d309dd2b22237c38'],
  '0.4.5-acrd.2': [58233205, '66356efcf905b413c6d84027c8ac726732b35c94fb76763d15fb84c20f55b8a1'],
  '0.4.5-acrd.3': [58239277, '760af6938a1fccca08d24a49c0554afebf11473bd7e72ed3f5cbdaf5343886eb'],
  '0.4.5-acrd.4': [58238704, '5e014c550f5a74e564fb49d0e5a6000206764cca4d2855e85479267542b81a3e'],
  '0.4.5-acrd.5': [58240185, 'e461b4fd3994f785aa75bd74c9d4c83fd01b476f4520f27b74c2354cc3ba9f60'],
  '0.4.5-acrd.6': [58242775, '0a3acef7e48954542d320a4b81451c791fc5e8f0b701027334e6ace15e029116'],
  '0.4.5-acrd.7': [58245374, '9aebe3e16231b4a53c3a9e83278356726f57526618cb7b440313cd22a959587b'],
  '0.4.5-acrd.8': [58246085, '4eeb94055307c02d08bc874c182bb232c9fe55776bbd76553bddadc56a19f07d'],
  '0.4.5-acrd.9': [58245971, 'da87778f133ebfe22186afc0642e74ca302faa473972759c7a24b81adf88043f'],
  '0.4.5-acrd.10': [58247851, 'b05525c87875b375df3f8132f422b899bf788a96e540f160ae7a3b72813a476a'],
  '0.4.5-acrd.11': [58247772, 'be3d5cef35f3af377a1dd9ac441fb668b4a546dcbd70df39bf4e93b6a639b8d4'],
  // (a remixed stage's splits in order: the 12 Dec REMIX day's clock ran on past its finish)
  '0.4.5-acrd.12': [58249576, '8078a44fcac30e5b91e95d61197c1c9ca76057466e8266c73605e2e75ec52c59'],
  // (a licence test's start and finish lines at the ends of its road: timed start to finish, licences.js LC.stageTimed)
  '0.4.5-acrd.13': [58250817, 'eac5fa50bc69f855adb0eed37b65086c9f7793517c9a3fc0f82cb6574132b73e'],
  // (a licence test's stop control after its finish; no ground over the road: Elatia's never ended, R6 under the ground)
  '0.4.5-acrd.14': [58255868, 'eb02ae669d48143c39333f7a3f62bc30f38ac342cad22d608ad56d395624d503'],
  // (room to stop after a licence test's finish on Fredriksberg: its stage ended 9 m after the line)
  '0.4.5-acrd.15': [58256277, '3fadb86388d9f783fe43f831ec0e46a1bf170e78fa7accb93cfb102ee4985903'],
  // (its menu tables' pictures found by row handles only: a licence stage's DT_Tracks row was broken by a name an
  // earlier stage added, and the game crashed as it started after a whole licence went in, issue #140. Stages as .15's)
  '0.4.5-acrd.16': [58256899, '22c439a04bfd0b3b58a345d5bbd61d1d6ebf2749d5691eb224bbc6221b193687'],
  // (acrd.17 makes acrd.15's stages faster: the app's own, client remix.MADE_BY; not listed here)
  // (a licence stage's ground as it is drawn: signs and rocks hung in the air, grass came through the road, ledges to
  // look under beside corners, 16 Dec 2026; its lines as before)
  '0.4.5-acrd.18': [58311387, 'c56cc0cdf1dc9340bdc969d8314a382f9a721e10f1e9d24755b242ac0930190c'],
  // (no net on the banks, no deep trench beside the road, no moss on it, 16 Dec 2026)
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
