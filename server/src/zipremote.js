// A zip on another server looked into without downloading it: its list of files, and one of its small files, by ranges of
// bytes (src/poolmods.js: which stages a package of ACR Launcher's library has; the packages are 40 MB to several GB). One
// over 4 GB too (zip64). As the /mods form does with a file on the sender's PC (src/modfile.js).

const LIST_MAX = 8 << 20;                          // (a mod's list is a few KB)
const num = (b, o, n) => { let v = 0; for (let i = n - 1; i >= 0; i--) v = v * 256 + b[o + i]; return v; };

/** The bytes from..to of the file at url (to not included) -> {bytes, total}. Throws when the server sends anything else: never
 *  the whole file. */
export async function bytesOfUrl(url, from, to, { get = fetch, timeout = 20000 } = {}) {
  const r = await get(url, { headers: { Range: `bytes=${from}-${to - 1}`, 'User-Agent': 'ACR-Daily' },
    signal: AbortSignal.timeout(timeout) });
  const total = +(/\/(\d+)$/.exec(r.headers.get('Content-Range') || '') || [])[1];
  if (r.status !== 206 || !total) {
    if (r.body) await r.body.cancel().catch(() => {});
    throw new Error(`no range of it (${r.status})`);
  }
  return { bytes: new Uint8Array(await r.arrayBuffer()), total };
}

/** Its list: [{name, method, crc (the CRC-32 of the file unpacked, eight letters), packed, size, at}]. length: how big the whole file is (asked for by its last bytes' places: ACR
 *  Launcher's server sends the whole file for a range counted from the end). Throws when it isn't a zip. opts.strict (src/zipcheck.js): also when
 *  its list isn't all there is to it, so that no reader sees another one; a file with a password has `locked`. */
export async function zipEntries(url, length, opts) {
  const { bytes: b, total } = await bytesOfUrl(url, Math.max(0, length - 65557), length, opts);
  if (total !== length) throw new Error(`it is ${total} bytes, not ${length}`);
  let i = b.length - 22;
  while (i >= 0 && num(b, i, 4) !== 0x06054b50) i--;
  if (i < 0) throw new Error('not a zip');
  let size = num(b, i + 12, 4), at = num(b, i + 16, 4), count = num(b, i + 10, 2);
  const strict = !!(opts && opts.strict);
  if (strict && i + 22 + num(b, i + 20, 2) !== b.length) throw new Error('not a zip');
  if (i >= 20 && num(b, i - 20, 4) === 0x07064b50) {
    const end = num(b, i - 12, 8), { bytes: e } = await bytesOfUrl(url, end, end + 56, opts);
    if (num(e, 0, 4) === 0x06064b50) [size, at, count] = [num(e, 40, 8), num(e, 48, 8), num(e, 32, 8)];
  }
  if (!size || size > LIST_MAX || at + size > total) throw new Error('not a zip');
  const first = total - b.length;
  const d = at >= first ? b.subarray(at - first, at - first + size) : (await bytesOfUrl(url, at, at + size, opts)).bytes;
  const out = [], td = new TextDecoder();
  let o = 0;
  for (; o + 46 <= d.length && num(d, o, 4) === 0x02014b50;) {
    const nl = num(d, o + 28, 2), xl = num(d, o + 30, 2), cl = num(d, o + 32, 2);
    const e = { name: td.decode(d.subarray(o + 46, o + 46 + nl)).replace(/\\/g, '/'), method: num(d, o + 10, 2), crc: num(d, o + 16, 4).toString(16).padStart(8, '0'), packed: num(d, o + 20, 4),
      size: num(d, o + 24, 4), at: num(d, o + 42, 4) };
    for (let x = o + 46 + nl; x + 4 <= o + 46 + nl + xl; x += 4 + num(d, x + 2, 2)) {
      if (num(d, x, 2) !== 1) continue;
      let p = x + 4;
      for (const k of ['size', 'packed', 'at']) if (e[k] === 0xffffffff) { e[k] = num(d, p, 8); p += 8; }
    }
    if (strict && num(d, o + 8, 2) & 1) e.locked = true;
    out.push(e);
    o += 46 + nl + xl + cl;
  }
  if (strict && (o !== d.length || out.length !== count)) throw new Error('not a zip');
  return out;
}

/** One of its files (an entry of zipEntries), at most `max` bytes unpacked. */
export async function zipFile(url, e, { max = 64 << 20, ...opts } = {}) {
  if (e.size > max || e.packed > max) throw new Error(`${e.name}: too big`);
  // (its own header's name and extra fields may be longer than the list's: asked for with some to spare)
  const { bytes: b } = await bytesOfUrl(url, e.at, e.at + 30 + e.name.length + 1024 + e.packed, opts);
  if (num(b, 0, 4) !== 0x04034b50) throw new Error('not a zip');
  const from = 30 + num(b, 26, 2) + num(b, 28, 2), part = b.subarray(from, from + e.packed);
  if (part.length < e.packed) throw new Error(`${e.name}: cut short`);
  if (e.method === 0) return part;
  if (e.method !== 8) throw new Error(`${e.name}: packed another way`);
  return new Uint8Array(await new Response(new Response(part).body.pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer());
}
