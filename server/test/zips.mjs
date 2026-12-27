// Zips made for the tests.
import { deflateRawSync } from 'node:zlib';

/** A zip of {name: bytes}, packed or stored. */
export function zip(files, { store = false } = {}) {
  const parts = [], dir = [];
  let at = 0;
  for (const [name, data] of files) {
    const n = Buffer.from(name), raw = Buffer.from(data), z = store ? raw : deflateRawSync(raw), h = Buffer.alloc(30), d = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(store ? 0 : 8, 8); h.writeUInt32LE(z.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(n.length, 26);
    d.writeUInt32LE(0x02014b50, 0); d.writeUInt16LE(store ? 0 : 8, 10); d.writeUInt32LE(z.length, 20); d.writeUInt32LE(raw.length, 24); d.writeUInt16LE(n.length, 28); d.writeUInt32LE(at, 42);
    parts.push(h, n, z); dir.push(d, n); at += 30 + n.length + z.length;
  }
  const cd = Buffer.concat(dir), e = Buffer.alloc(22);
  e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(files.length, 10); e.writeUInt32LE(cd.length, 12); e.writeUInt32LE(at, 16);
  return Buffer.concat([...parts, cd, e]);
}
/** One of exactly `size` bytes with a mod's file in it, filled with `fill`. */
export const zipOf = (size, fill) => { const of = (n) => zip([['Mod_P.pak', Buffer.alloc(n, fill)]], { store: true }); return of(size - of(0).length); };
