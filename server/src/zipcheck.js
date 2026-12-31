// What a file kept here may hold (src/modhost.js; the user, 27 Dec 2026, on viruses in uploads: R2 scans nothing). The app takes only
// .pak, .ucas, .utoc and .tcacr out of a mod and runs none of it; but anyone can get the whole file in a browser, from this site, so it
// may not have a program in it. Looked at twice by the same rules: in the sender's browser before anything goes up (src/modsendpage.js),
// and here once it is all in, by the zip's list alone (a few KB of a file of up to 6 GB), which nobody gets around.
//
//   .zip     only the mod's files, pictures and plain text: anything else, a zip in it too, is refused
//   .tcacr   (a zip as well: a stage's shapes, textures and notes, in formats of its own) anything Windows would run or open as a page
//   .7z .rar can't be looked into here: not kept here, a link only
//
// It is no virus scanner: what a .pak itself holds is the game's to read, and the admin's to judge.

import { zipEntries } from './zipremote.js';

// (as patterns of text: the page's script has the same ones, oddJs)
const FINE = '^(?:.*\\.(?:pak|ucas|utoc|tcacr|txt|md|nfo|csv|json|png|jpe?g|webp|gif|bmp)|readme|licen[cs]e|\\.ds_store|thumbs\\.db)$';
const RUNS = '(?:^|\\.)(?:exe|dll|com|scr|pif|cpl|sys|drv|ocx|xll|msi|msp|mst|msix|msixbundle|appx|appinstaller|application|gadget|bat|cmd|ps1|psm1|psd1|vb|vbs|vbe|js|jse|mjs|wsf|wsh|hta|sct|py|pyw|pyc|pyz|jar|sh|lua'
  + '|lnk|url|website|scf|reg|inf|ini|htm|html|mht|mhtml|xhtml|svg|chm|pdf|rtf|docm?|docx|xlsm?|xlsx|pptm?|iso|img|vhd|vhdx|cab|zip|7z|rar|gz|tar|library-ms|search-ms|settingcontent-ms)$';
// (names Windows reads otherwise than they look: a stream, a letter that turns the text round, a dot or space at the end; or out of the folder)
const TRICK = '[\\u0000-\\u001f\\u007f\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069:*?"<>|]|[. ](?:/|$)|(?:^|/)\\.\\.(?:/|$)|^/';

/** The page's own: oddOne(names, bundle) -> the first name that may not be in it, or ''. No backticks and no ${ in it. */
export const oddJs = () => `var ODD=[${JSON.stringify(FINE)},${JSON.stringify(RUNS)},${JSON.stringify(TRICK)}].map(function(x){return new RegExp(x,'i')});${ODD_JS}`;
const ODD_JS = String.raw`
  function oddOne(names,bundle){for(var i=0;i<names.length;i++){var n=names[i];if(ODD[2].test(n))return n;if(/\/$/.test(n))continue;
    var last=n.split('/').pop();if(bundle?ODD[1].test(last):!ODD[0].test(last))return n}return ''}`;
const R = [FINE, RUNS, TRICK].map((x) => new RegExp(x, 'i'));
export function oddOne(names, bundle) {
  return names.find((n) => R[2].test(n) || (!n.endsWith('/') && (bundle ? R[1].test(n.split('/').pop()) : !R[0].test(n.split('/').pop())))) || '';
}

/** Whether a file of this name can be kept here at all: one that can be looked into. */
export const lookable = (name) => /\.(zip|tcacr)$/i.test(name);

/** A file in a bucket (name: what its sender called it) -> {error} (why it can't be kept), or null. */
export async function refusedInside(bucket, key, name, size) {
  const read = async (from, to) => { const o = await bucket.get(key, { range: { offset: from, length: to - from } }); return o ? new Uint8Array(await new Response(o.body).arrayBuffer()) : new Uint8Array(0); };
  const get = async (_url, { headers }) => {
    const [, a, b] = /^bytes=(\d+)-(\d+)$/.exec(headers.Range), bytes = await read(+a, +b + 1);
    return new Response(bytes, { status: 206, headers: { 'Content-Range': `bytes ${a}-${b}/${size}` } });
  };
  const bundle = /\.tcacr$/i.test(name), bad = { error: "the zip could not be read. Please create it again and resubmit it" };
  const top = await read(0, Math.min(4, size));
  if (!(top[0] === 0x50 && top[1] === 0x4b && top[2] === 3 && top[3] === 4)) return bad;          // (a program with a zip behind it)
  let list;
  try {
    list = await zipEntries('r2', size, { get, strict: true });
  } catch (e) {
    if (e instanceof Error && e.message === 'not a zip') return bad;
    throw e;                                             // (the bucket didn't answer: nothing is known, asked again)
  }
  if (list.some((e) => e.locked)) return { error: 'the zip is password-protected. Please submit it without a password' };
  const odd = oddOne(list.map((e) => e.name), bundle);
  const said = odd.replace(/[^\x20-\x7e\u00a0-\u1fff\u2c00-\ud7ff]/g, '?').slice(-80);
  if (odd) return { error: `${said} is not accepted: only mod files, pictures and plain text can be uploaded. Please remove it or use an external link` };
  const has = list.map((e) => e.name.toLowerCase());
  return (bundle ? has.includes('stage/stage.json') : has.some((n) => /\.(pak|ucas|utoc|tcacr)$/.test(n))) ? null : { error: "the file contains no game files" };
}
