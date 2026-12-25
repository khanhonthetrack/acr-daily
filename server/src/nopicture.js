// A driver without a picture (an email account, or Steam didn't give theirs) shows a "?" instead of nothing or initials
// (the user, 25 Dec 2026). Put in as the API's answers are written, in one place: the website, every app out already and
// the overlays show it by themselves, and the database still says who has none.

export const NO_PICTURE = '/brand/no-picture.png';
// ... and one who set no flag a "?" flag: the pages' own flag() draws it (the API's `country` stays null: the app and the
// profile page need to know), the app its own copy (avatars.py)
export const NO_FLAG = '/brand/no-flag.png';
let site = 'https://acrdaily.com';

/** The address the picture is served from (index.js, each request: always the same one for a server). */
export function pictureSite(url) { site = String(url || site).replace(/\/+$/, ''); }

/** An API answer as JSON text, each `avatar` that is null the "?". (On the text, not with a replacer called for every
 *  value: the boards are big and the CPU time short. A text someone wrote can't match: its quotes are escaped.) */
export const jsonText = (data) => {
  const s = JSON.stringify(data);
  return s === undefined ? s : s.replaceAll('"avatar":null', `"avatar":${JSON.stringify(site + NO_PICTURE)}`);
};
