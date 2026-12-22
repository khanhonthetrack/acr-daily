using System.Buffers.Binary;
using System.Numerics;
using System.Runtime.InteropServices;

namespace AcrRef;

/// Cooked StaticMesh packages of our own (UE 5.6), written over a small game mesh as the template (its package, body
/// setup and trailing blocks): one LOD, 32-bit indices, no Nanite, no cards. The template's LOD is read field by field
/// first, and re-written with its own values must come out byte for byte (Template.Check), so a game update that moves
/// something is an error and not a broken mesh.
internal sealed class TcMesh
{
    [StructLayout(LayoutKind.Sequential)]
    public struct Vtx { public Vector3 P, N; public Vector4 T; public Vector2 U0, U1; public uint Color; }

    public sealed class Section
    {
        public string Material = "";
        public readonly List<Vtx> V = new();
        public readonly List<int> I = new();
    }

    public const string TemplatePath = "/Game/Props/RallyProps/NoPublicSign/SM_NoPublicSignB";
    const int HeadEnd = 105;                               // the template's properties end here

    readonly string _file;
    readonly byte[] _head, _tail;                          // between the properties and the LODs; after the LOD's buffers

    public TcMesh(string legacy)
    {
        _file = Path.Combine(legacy, "acr", "Content", TemplatePath["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar) + ".uasset");
        var pkg = new LegacyPackage(_file);
        if (pkg.ExportCount != 2 || pkg.ExportClass(1) != "StaticMesh") throw new InvalidDataException($"{TemplatePath}: not the expected package");
        var d = pkg.GetExportData(1);
        var r = new Reader(d);
        // properties
        r.Expect("03061403"); int mats = r.I32(); if (mats != 1) r.Bad("materials");
        r.P = HeadEnd;
        r.Expect("00000000");                              // no object guid
        int headAt = r.P;
        r.Expect("0500"); r.Expect("01000000"); r.Expect("01000000"); r.Expect("00000000");
        r.P += 16; r.Expect("00000000");                   // lighting guid, no sockets
        _head = d[headAt..r.P];
        r.Expect("01000000");                              // one LOD
        int lodAt = r.P;
        r.Expect("0508"); int ns = r.I32(); if (ns != 1) r.Bad("sections");
        r.P += 40;
        r.P += 56;                                         // bounds
        r.Expect("00000000"); r.Expect("00000000"); r.Expect("01000000"); r.Expect("00000000");
        r.Expect("0508");
        int stride = r.I32(), nv = r.I32(); if (stride != 12 || r.I32() != 12 || r.I32() != nv) r.Bad("positions");
        int posAt = r.P; r.P += 12 * nv;
        r.Expect("0500"); if (r.I32() != 1 || r.I32() != nv || r.I32() != 0 || r.I32() != 0) r.Bad("vertex buffer");
        if (r.I32() != 8 || r.I32() != nv) r.Bad("tangents"); int tanAt = r.P; r.P += 8 * nv;
        if (r.I32() != 4 || r.I32() != nv) r.Bad("uvs"); int uvAt = r.P; r.P += 4 * nv;
        r.Expect("0500"); if (r.I32() != 0 || r.I32() != 0) r.Bad("colours");
        int i0 = r.IndexBuffer(out var idx); r.IndexBuffer(out var rev); int i1 = r.IndexBuffer(out var depth); r.IndexBuffer(out _);
        r.P += 24;                                         // area samplers: one section and the whole
        int bufBytes = r.I32(), depthBytes = r.I32(); r.Expect("00000000");
        if (bufBytes != 24 * nv + i0 + i1 || depthBytes != i1) r.Bad("buffer sizes");
        int lodEnd = r.P;
        r.Expect("01");                                    // inlined LODs
        int naniteAt = r.P;
        r.P = d.Length;
        // the tail kept from here: Nanite (none), then our own writing of what follows
        int cardAt = IndexOf(d, naniteAt, Convert.FromHexString("050001000000"));
        _tail = d[(lodEnd)..cardAt];
        r.P = cardAt + 6 + 49 + 4 + 4 + 2 * 61;            // cards: a box, two-sided flag, two cards
        r.Expect("0501");                                  // no distance field data
        r.P += 56; r.Expect("01");
        for (int i = 0; i < 8; i++) { r.Expect("01000000"); r.P += 4; }
        r.Expect("0500"); r.Expect("00000000"); if (r.I32() != 1) r.Bad("trailing materials");
        r.P += 40;
        if (r.P != d.Length) r.Bad("end");

        // proof: the template's LOD written by our own code
        var v = new Vtx[nv];
        for (int i = 0; i < nv; i++)
        {
            v[i].P = MemoryMarshal.Read<Vector3>(d.AsSpan(posAt + i * 12));
        }
        using var ms = new MemoryStream();
        var w = new BinaryWriter(ms);
        WriteLod(w, [(0, idx.Length / 3, 0, nv - 1)], d.AsSpan(lodAt + 6 + 40, 56).ToArray(), v,
            d.AsSpan(tanAt, 8 * nv).ToArray(), d.AsSpan(uvAt, 4 * nv).ToArray(), 1, null, idx, depth, false);
        w.Flush();
        if (!ms.ToArray().AsSpan().SequenceEqual(d.AsSpan(lodAt, lodEnd - lodAt))) throw new InvalidDataException($"{TemplatePath}: its mesh data does not round trip");
    }

    static int IndexOf(byte[] d, int from, byte[] pat)
    {
        int i = d.AsSpan(from).IndexOf(pat);
        return i < 0 ? throw new InvalidDataException("mesh template: pattern not found") : from + i;
    }

    sealed class Reader(byte[] d)
    {
        public int P;
        public void Bad(string what) => throw new InvalidDataException($"{TemplatePath}: unexpected {what} at {P}");
        public int I32() { int v = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(P)); P += 4; return v; }
        public void Expect(string hex)
        {
            var b = Convert.FromHexString(hex);
            if (!d.AsSpan(P, b.Length).SequenceEqual(b)) Bad($"bytes (wanted {hex})");
            P += b.Length;
        }
        public int IndexBuffer(out int[] idx)
        {
            if (I32() != 0 || I32() != 1) Bad("index buffer");
            int n = I32(); idx = new int[n / 2];
            for (int i = 0; i < idx.Length; i++) idx[i] = BinaryPrimitives.ReadUInt16LittleEndian(d.AsSpan(P + i * 2));
            P += n; Expect("00000000");
            return n;
        }
    }

    static void WriteLod(BinaryWriter w, List<(int first, int tris, int min, int max)> secs, byte[] bounds, Vtx[] v, byte[] tan, byte[] uv, int nuv,
                         byte[]? col, int[] idx, int[]? depth, bool wide, bool fullUv = false)
    {
        int nv = v.Length;
        w.Write((byte)5); w.Write((byte)8);
        w.Write(secs.Count);
        for (int i = 0; i < secs.Count; i++)
        {
            w.Write(i); w.Write(secs[i].first); w.Write(secs[i].tris); w.Write(secs[i].min); w.Write(secs[i].max);
            w.Write(1); w.Write(1); w.Write(0); w.Write(1); w.Write(1);
        }
        w.Write(bounds);
        w.Write(0f); w.Write(0); w.Write(1); w.Write(0);
        w.Write((byte)5); w.Write((byte)8);
        w.Write(12); w.Write(nv); w.Write(12); w.Write(nv);
        var pos = new byte[12 * nv];
        for (int i = 0; i < nv; i++) MemoryMarshal.Write(pos.AsSpan(i * 12), in v[i].P);
        w.Write(pos);
        w.Write((short)5); w.Write(nuv); w.Write(nv); w.Write(fullUv ? 1 : 0); w.Write(0);
        w.Write(8); w.Write(nv); w.Write(tan);
        w.Write(fullUv ? 8 : 4); w.Write(nv * nuv); w.Write(uv);
        w.Write((short)5); w.Write(col is null ? 0 : 4); w.Write(col is null ? 0 : nv);
        if (col is not null) { w.Write(4); w.Write(nv); w.Write(col); }
        int Index(int[]? a)
        {
            a ??= [];
            bool wd = wide && a.Length > 0;
            byte[] b;
            if (wd) b = MemoryMarshal.AsBytes(a.AsSpan()).ToArray();
            else { b = new byte[a.Length * 2]; for (int i = 0; i < a.Length; i++) BinaryPrimitives.WriteUInt16LittleEndian(b.AsSpan(i * 2), (ushort)a[i]); }
            w.Write(wd ? 1 : 0); w.Write(1); w.Write(b.Length); w.Write(b); w.Write(0);
            return b.Length;
        }
        int i0 = Index(idx); Index(null); int i1 = Index(depth); Index(null);
        w.Write(new byte[12 * (secs.Count + 1)]);
        w.Write((12 + 8 + (fullUv ? 8 : 4) * nuv + (col is null ? 0 : 4)) * nv + i0 + i1); w.Write(i1); w.Write(0);
    }

    static sbyte S(float f) => (sbyte)Math.Clamp(MathF.Round(f * 127), -127, 127);

    /// Writes a mesh package (vertices in cm about its own origin); returns its bounds' radius (cm).
    public float Write(string outRoot, string path, IReadOnlyList<Section> sections)
    {
        var secs = sections.Where(s => s.I.Count > 0).ToList();
        if (secs.Count == 0) throw new ArgumentException($"{path}: no triangles");
        int nv = secs.Sum(s => s.V.Count), ni = secs.Sum(s => s.I.Count);
        var v = new Vtx[nv]; var idx = new int[ni];
        var ranges = new List<(int, int, int, int)>();
        bool uv1 = false, colour = false;
        int vo = 0, io = 0;
        foreach (var s in secs)
        {
            s.V.CopyTo(v, vo);
            for (int i = 0; i < s.I.Count; i++) idx[io + i] = s.I[i] + vo;
            ranges.Add((io, s.I.Count / 3, vo, vo + s.V.Count - 1));
            vo += s.V.Count; io += s.I.Count;
        }
        Vector3 lo = new(float.MaxValue), hi = new(float.MinValue);
        foreach (ref var x in v.AsSpan())
        {
            lo = Vector3.Min(lo, x.P); hi = Vector3.Max(hi, x.P);
            uv1 |= x.U1 != Vector2.Zero; colour |= x.Color != 0xFFFFFFFF;
        }
        if (!float.IsFinite((hi - lo).Length())) throw new InvalidDataException($"{path}: a vertex is not a number");
        var c = (lo + hi) / 2; var e = (hi - lo) / 2; float radius = e.Length();
        var bounds = new byte[56];
        int bi = 0;
        foreach (var f in new[] { c.X, c.Y, c.Z, e.X, e.Y, e.Z, radius }) BinaryPrimitives.WriteDoubleLittleEndian(bounds.AsSpan(8 * bi++), f);

        int nuv = uv1 ? 2 : 1;
        var tan = new byte[8 * nv]; var uv = new byte[8 * nuv * nv]; var col = colour ? new byte[4 * nv] : null;
        for (int i = 0; i < nv; i++)
        {
            ref var x = ref v[i];
            tan[i * 8] = (byte)S(x.T.X); tan[i * 8 + 1] = (byte)S(x.T.Y); tan[i * 8 + 2] = (byte)S(x.T.Z); tan[i * 8 + 3] = 127;
            tan[i * 8 + 4] = (byte)S(x.N.X); tan[i * 8 + 5] = (byte)S(x.N.Y); tan[i * 8 + 6] = (byte)S(x.N.Z); tan[i * 8 + 7] = (byte)(x.T.W < 0 ? -127 : 127);
            void H(int at, float f) => BinaryPrimitives.WriteSingleLittleEndian(uv.AsSpan(at), f);
            H(i * 8 * nuv, x.U0.X); H(i * 8 * nuv + 4, x.U0.Y);
            if (uv1) { H(i * 16 + 8, x.U1.X); H(i * 16 + 12, x.U1.Y); }
            if (col is not null) BinaryPrimitives.WriteUInt32LittleEndian(col.AsSpan(i * 4), x.Color);
        }

        var pkg = new LegacyPackage(_file);
        string obj = path[(path.LastIndexOf('/') + 1)..], old = TemplatePath[(TemplatePath.LastIndexOf('/') + 1)..];
        // materials: the template's import takes the first one's name; more are added
        var imports = new int[secs.Count];
        for (int i = 0; i < secs.Count; i++)
        {
            var m = secs[i].Material;
            if (i == 0)
            {
                int mi = Enumerable.Range(0, pkg.ImportCount).Single(k => pkg.ImportClassName(k) == "MaterialInstanceConstant");
                pkg.RenameName(pkg.FindName(pkg.ImportName(-pkg.ImportOuter(mi) - 1)), m);
                pkg.RenameName(pkg.FindName(pkg.ImportName(mi)), m[(m.LastIndexOf('/') + 1)..]);
                imports[0] = -mi - 1;
            }
            else
            {
                int pk = pkg.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (m, 0));
                imports[i] = pkg.FindOrAddImport(("/Script/Engine", 0), ("MaterialInstanceConstant", 0), pk, (m[(m.LastIndexOf('/') + 1)..], 0));
            }
        }
        int slot = pkg.FindName("standardSurface1");
        if (slot < 0) throw new InvalidDataException("mesh template: no slot name");
        using var ms = new MemoryStream();
        var w = new BinaryWriter(ms);
        const float density = 100;
        w.Write(Convert.FromHexString("03061403")); w.Write(secs.Count);
        for (int i = 0; i < secs.Count; i++)
        {
            w.Write(Convert.FromHexString("800B10")); w.Write(imports[i]);
            w.Write(slot); w.Write(i); w.Write(slot); w.Write(i);
            w.Write(Convert.FromHexString("800D3A")); w.Write((byte)1); w.Write(density);
        }
        w.Write(density); w.Write(64); w.Write((byte)0); w.Write((byte)7); w.Write(bounds);
        w.Write(0);
        w.Write(_head);
        w.Write(1);
        bool wide = nv > 65535;
        WriteLod(w, ranges, bounds, v, tan, uv, nuv, col, idx, null, wide, true);
        w.Write(_tail);
        w.Write((short)5); w.Write(0);                     // no cards
        w.Write((byte)5); w.Write((byte)1);                // no distance field
        w.Write(bounds); w.Write((byte)1);
        for (int i = 0; i < 8; i++) { w.Write(1); w.Write(i == 0 ? 2f : 0f); }
        w.Write((short)5); w.Write(0); w.Write(secs.Count);
        for (int i = 0; i < secs.Count; i++)
        {
            w.Write(imports[i]); w.Write(slot); w.Write(i); w.Write(1); w.Write(0);
            w.Write(density); w.Write(0f); w.Write(0f); w.Write(0f); w.Write(0);
        }
        w.Flush();
        pkg.SetExportData(1, ms.ToArray());
        var deps = pkg.ExportDeps(1);
        int[] D(string k) => deps.Where(x => x.kind == k).Select(x => x.index).ToArray();
        pkg.SetExportDeps(1, D("SBS"), D("CBS").Concat(imports).Distinct().ToArray(), D("SBC"), D("CBC"));
        pkg.RenameName(pkg.FindName(old), obj);
        pkg.RenameName(pkg.FindName(TemplatePath), path);
        pkg.SetPackageName(path);
        pkg.SaveTo(Path.Combine(outRoot, "acr", "Content", path["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar) + ".uasset"));
        return radius;
    }
}
