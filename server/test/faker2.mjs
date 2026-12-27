// An R2 bucket in memory, as the Workers binding has it: whole objects, ranges of them (asked for with the request's headers, or {offset, length}), and uploads in
// parts with R2's own rules (5 MB at least and all the same size but the last; minPart: smaller ones for a test).
const all = async (b) => Buffer.from(b instanceof ReadableStream || b instanceof Blob ? await new Response(b).arrayBuffer() : b);
export function fakeR2({ minPart = 5 << 20 } = {}) {
  const objects = new Map(), ups = new Map();
  let n = 0;
  const upload = (key, id) => ({ key, uploadId: id,
    uploadPart: async (k, body) => { const u = ups.get(id); if (!u) throw new Error('NoSuchUpload'); const b = await all(body), etag = `e${k}-${b.length}-${++n}`; u.set(k, { b, etag }); return { partNumber: k, etag }; },
    abort: async () => { ups.delete(id); },
    complete: async (parts) => {
      const u = ups.get(id);
      if (!u) throw new Error('NoSuchUpload');
      const got = parts.map((p) => { const x = u.get(p.partNumber); if (!x || x.etag !== p.etag) throw new Error('InvalidPart'); return x.b; });
      if (got.slice(0, -1).some((b) => b.length < minPart || b.length !== got[0].length)) throw new Error('EntityTooSmall');
      const b = Buffer.concat(got);
      objects.set(key, b); ups.delete(id);
      return { key, size: b.length };
    } });
  return { objects, ups,
    put: async (key, body) => { objects.set(key, await all(body)); },
    head: async (key) => (objects.has(key) ? { key, size: objects.get(key).length } : null),
    delete: async (key) => { objects.delete(key); },
    get: async (key, { range } = {}) => {
      const b = objects.get(key);
      if (!b) return null;
      if (range && range.length != null) { const c = b.subarray(range.offset || 0, (range.offset || 0) + range.length); return { size: b.length, range, body: new Blob([c]).stream() }; }
      const m = /^bytes=(\d*)-(\d*)$/.exec((range && range.get && range.get('Range')) || '');
      const from = !m ? 0 : m[1] ? +m[1] : b.length - +m[2], to = m && m[1] && m[2] ? Math.min(+m[2] + 1, b.length) : b.length;
      return { size: b.length, range: { offset: from, length: to - from }, body: new Blob([b.subarray(from, to)]).stream() };
    },
    createMultipartUpload: async (key) => { const id = `up${++n}`; ups.set(id, new Map()); return upload(key, id); },
    resumeMultipartUpload: upload };
}
