using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text.Json.Nodes;
using CUE4Parse.FileProvider;
using V3 = AcrRef.Splines.V3;

namespace AcrRef;

/// The drawn world of a .tcacr stage (tc-import): render/visual.glb cut into tiles, each a static mesh of the stage's own
/// (TcMesh) on a copy of the game's START board actor (GameProps.PropActor), its ground painted from the stage's ground
/// map and detail textures, and its grass, pebbles and trees as instances of the player's own game's meshes by path.
internal static class TcVisuals
{
    const int Tile = 256, FarTile = 1024, Cell = 64;       // m
    const float NearM = 16, RingM = 120;                   // ground painted finely / coarsely within this of the road
    const int NearPx = 1024, RingPx = 1024;
    const float DetailDrawCm = 60000, ObjectDrawCm = 180000;

    // ---- a glb read a primitive at a time (visual.glb is close to a gigabyte) ------------------------------------------

    sealed class BigGlb : IDisposable
    {
        readonly FileStream _f; readonly long _bin; public readonly JsonNode Json;
        public BigGlb(string path)
        {
            _f = File.OpenRead(path);
            var h = new byte[20]; _f.ReadExactly(h);
            if (BinaryPrimitives.ReadUInt32LittleEndian(h) != 0x46546C67) throw new InvalidDataException($"{path} is not a glb");
            int n = BinaryPrimitives.ReadInt32LittleEndian(h.AsSpan(12));
            var j = new byte[n]; _f.ReadExactly(j);
            Json = JsonNode.Parse(j)!; _bin = 20 + n + 8;
        }
        public T[] Read<T>(int accessor, int comps, int type) where T : unmanaged
        {
            var a = Json["accessors"]![accessor]!; var v = Json["bufferViews"]![a["bufferView"]!.GetValue<int>()]!;
            if (a["componentType"]!.GetValue<int>() != type || v["byteStride"] is not null) throw new NotSupportedException("visual.glb: unexpected accessor layout");
            var r = new T[a["count"]!.GetValue<int>() * comps];
            _f.Position = _bin + (v["byteOffset"]?.GetValue<long>() ?? 0) + (a["byteOffset"]?.GetValue<long>() ?? 0);
            _f.ReadExactly(MemoryMarshal.AsBytes(r.AsSpan()));
            return r;
        }
        public void Dispose() => _f.Dispose();
    }

    sealed class TileMesh
    {
        public required Vector3 Origin; public required string Name; public float DrawCm;
        public readonly Dictionary<string, TcMesh.Section> Sections = new();
        public TcMesh.Section Sec(string mat)
        {
            if (!Sections.TryGetValue(mat, out var s)) Sections[mat] = s = new TcMesh.Section { Material = mat };
            return s;
        }
    }

    internal sealed record Placed(List<ActorClone.Spec> Specs, List<Action<LegacyPackage>> After);

    public static JsonObject Build(LegacyPackage cell, StageBuild.Ir ir, StageBuild.Placement pl, string legacy, string outRoot, string packageRoot,
                                   Toml cfg, DefaultFileProvider provider, string cellsDir, double grassDensity)
    {
        var rep = new JsonObject { ["tc"] = 1 };
        var mats = new Materials(cfg, ir, legacy, outRoot, packageRoot);
        var route = new RoadDistance(ir.Centre.Select(pl.ToUe).Select(p => new Vector2((float)(p.X / 100), (float)(p.Y / 100))));
        var tiles = new Dictionary<(string layer, int x, int y), TileMesh>();
        TileMesh TileOf(string layer, int x, int y, int size, float draw)
        {
            if (!tiles.TryGetValue((layer, x, y), out var t))
                tiles[(layer, x, y)] = t = new TileMesh
                {
                    Origin = new Vector3((x + 0.5f) * size * 100, (y + 0.5f) * size * 100, 0), DrawCm = draw,
                    Name = $"SM_{layer}_{x}_{y}".Replace('-', 'm'),
                };
            return t;
        }

        double th = pl.ThetaDeg * Math.PI / 180, cs = Math.Cos(th), sn = Math.Sin(th);
        Vector3 Dir(Vector3 n) => new((float)(cs * n.X + sn * n.Z), (float)(-sn * n.X + cs * n.Z), n.Y);

        HashSet<(int, int)>? near = null, ring = null;
        Dictionary<(TcMesh.Section, Vector3), int>? gmap = null;
        using (var glb = new BigGlb(Path.Combine(ir.Dir, "render", "visual.glb")))
        {
            var names = glb.Json["materials"]!.AsArray().Select(m => m!["name"]!.GetValue<string>()).ToArray();
            long tris = 0, dropped = 0; int prims = 0;
            foreach (var prim in glb.Json["meshes"]!.AsArray().SelectMany(m => m!["primitives"]!.AsArray()))
            {
                var at = prim!["attributes"]!;
                var pos = glb.Read<Vector3>(at["POSITION"]!.GetValue<int>(), 1, 5126);
                var uv0 = glb.Read<Vector2>(at["TEXCOORD_0"]!.GetValue<int>(), 1, 5126);
                var uv1 = at["TEXCOORD_1"] is { } a1 ? glb.Read<Vector2>(a1.GetValue<int>(), 1, 5126) : null;
                var col = at["COLOR_0"] is { } ac ? glb.Read<Vector4>(ac.GetValue<int>(), 1, 5126) : null;
                var idx = glb.Read<int>(prim["indices"]!.GetValue<int>(), 1, 5125);
                var name = names[prim["material"]!.GetValue<int>()];
                var m = mats.Info(name);
                dropped += Add(m, pos, uv0, uv1, col, idx);
                tris += idx.Length / 3; prims++;
            }
            rep["source"] = $"{prims} primitives, {tris} triangles ({dropped} degenerate left out)";
            Console.WriteLine($"tc visuals: {rep["source"]}");
        }

        long Add(Materials.Mat m, Vector3[] pos, Vector2[] uv0, Vector2[]? uv1, Vector4[]? col, int[] idx)
        {
            int nt = idx.Length / 3; long bad = 0;
            // metres in the UE frame (x, y plan, z up), kept as doubles until a tile's origin is taken off
            var ue = new V3[pos.Length];
            for (int i = 0; i < pos.Length; i++) { var p = pl.ToPhysics(pos[i].X, pos[i].Y, pos[i].Z); ue[i] = new V3(p.X, p.Z, p.Y); }
            // smooth normals over faces that meet at one point within ~50 degrees of each other
            var weld = new Dictionary<Vector3, int>(pos.Length); var pid = new int[pos.Length];
            for (int i = 0; i < pos.Length; i++) { if (!weld.TryGetValue(pos[i], out int k)) weld[pos[i]] = k = weld.Count; pid[i] = k; }
            var head = new int[weld.Count]; Array.Fill(head, -1);
            var clN = new List<Vector3>(); var clNext = new List<int>();
            var corner = new int[nt * 3];
            bool up = m.Kind is "terrain9" or "road" or "roadside" or "gravelside" or "line" or "decal" or "water" || m.UpNormals;
            for (int t = 0; t < nt; t++)
            {
                Vector3 a = pos[idx[t * 3]], b = pos[idx[t * 3 + 1]], c = pos[idx[t * 3 + 2]];
                var n = Vector3.Cross(b - a, c - a); float l = n.Length();
                if (!(l > 1e-9f)) { corner[t * 3] = -1; bad++; continue; }
                var u = n / l;
                if (up && u.Y < 0) { u = -u; n = -n; }
                if (m.UpNormals) { u = Vector3.UnitY; n = u * l; }
                for (int k = 0; k < 3; k++)
                {
                    int p = pid[idx[t * 3 + k]], q = head[p];
                    while (q >= 0 && Vector3.Dot(Vector3.Normalize(clN[q]), u) < 0.62f) q = clNext[q];
                    if (q < 0) { q = clN.Count; clN.Add(n); clNext.Add(head[p]); head[p] = q; } else clN[q] += n;
                    corner[t * 3 + k] = q;
                }
            }
            // the triangles, into their tiles; a ground triangle always faces up (the ground's own winding is not trusted)
            var made = new Dictionary<TcMesh.Section, Dictionary<long, int>>();
            bool ground = m.Kind is not ("opaque" or "masked" or "foliage");
            float mean = 0;
            if (!ground)
            {
                double s = 0; int n = 0;
                for (int t = 0; t < nt; t += Math.Max(1, nt / 2000)) { s += Vector3.Distance(pos[idx[t * 3]], pos[idx[t * 3 + 1]]); n++; }
                mean = (float)(s / Math.Max(1, n));
            }
            string layer = ground ? "Ground" : mean < 0.3f ? "Detail" : "Objects";
            float draw = ground ? 0 : mean < 0.3f ? DetailDrawCm : ObjectDrawCm;
            TcMesh.Vtx Make(int v, int cl)
            {
                var vt = new TcMesh.Vtx { N = Vector3.Normalize(Dir(Vector3.Normalize(clN[cl]))), Color = 0xFFFFFFFF };
                m.Uv(uv0[v], uv1 is null ? Vector2.Zero : uv1[v], out vt.U0, out vt.U1);
                if (col is not null) { var c = col[v]; vt.Color = Bgra(c); }
                return vt;
            }
            for (int t = 0; t < nt; t++)
            {
                if (corner[t * 3] < 0) continue;
                int ia = idx[t * 3], ib = idx[t * 3 + 1], ic = idx[t * 3 + 2], ka = corner[t * 3], kb = corner[t * 3 + 1], kc = corner[t * 3 + 2];
                V3 a = ue[ia], b = ue[ib], c = ue[ic];
                if (up && Vector3.Cross(pos[ib] - pos[ia], pos[ic] - pos[ia]).Y < 0) { (ib, ic) = (ic, ib); (kb, kc) = (kc, kb); (b, c) = (c, b); }
                if (m.Kind == "terrain9") { Terrain(a, b, c, Make(ia, ka).N, Make(ib, kb).N, Make(ic, kc).N); continue; }
                int tx = (int)Math.Floor((a.X + b.X + c.X) / 3 / Tile), ty = (int)Math.Floor((a.Y + b.Y + c.Y) / 3 / Tile);
                var tile = TileOf(layer, tx, ty, Tile, draw);
                var sec = tile.Sec(m.Path);
                if (!made.TryGetValue(sec, out var map)) made[sec] = map = new();
                int V(int v, int cl, V3 p)
                {
                    long key = ((long)v << 32) | (uint)cl;
                    if (map.TryGetValue(key, out int o)) return o;
                    var vt = Make(v, cl);
                    vt.P = new Vector3((float)(p.X * 100 - tile.Origin.X), (float)(p.Y * 100 - tile.Origin.Y), (float)(p.Z * 100 + m.LiftCm));
                    sec.V.Add(vt);
                    return map[key] = sec.V.Count - 1;
                }
                sec.I.Add(V(ia, ka, a)); sec.I.Add(V(ib, kb, b)); sec.I.Add(V(ic, kc, c));
            }
            return bad;
        }

        // ---- the ground: fine tiles by the road, coarser ones round them, the stage's ground map beyond -----------------
        void Zones()
        {
            near = new(); ring = new(); gmap = new();
            var line = ir.Centre.Select(pl.ToUe).Select(p => new Vector2((float)(p.X / 100), (float)(p.Y / 100))).ToList();
            void Mark(HashSet<(int, int)> set, Vector2 p, float r, int size)
            {
                for (int y = (int)MathF.Floor((p.Y - r) / size); y <= (int)MathF.Floor((p.Y + r) / size); y++)
                    for (int x = (int)MathF.Floor((p.X - r) / size); x <= (int)MathF.Floor((p.X + r) / size); x++) set.Add((x, y));
            }
            for (int i = 0; i + 1 < line.Count; i++)
            {
                int n = Math.Max(1, (int)(Vector2.Distance(line[i], line[i + 1]) / 8));
                for (int k = 0; k <= n; k++) { var p = Vector2.Lerp(line[i], line[i + 1], (float)k / n); Mark(near, p, NearM, Cell); Mark(ring, p, RingM, Tile); }
            }
        }
        void Terrain(V3 a, V3 b, V3 c, Vector3 na, Vector3 nb, Vector3 nc)
        {
            if (near is null) Zones();
            static int F(double v, int s) => (int)Math.Floor(v / s);
            double x0 = Math.Min(a.X, Math.Min(b.X, c.X)), x1 = Math.Max(a.X, Math.Max(b.X, c.X)), y0 = Math.Min(a.Y, Math.Min(b.Y, c.Y)), y1 = Math.Max(a.Y, Math.Max(b.Y, c.Y));
            bool Any(HashSet<(int, int)> set, int size)
            {
                for (int y = F(y0, size); y <= F(y1, size); y++) for (int x = F(x0, size); x <= F(x1, size); x++) if (set.Contains((x, y))) return true;
                return false;
            }
            var poly = new List<(V3 p, Vector3 n)> { (a, na), (b, nb), (c, nc) };
            int step = Any(near!, Cell) ? Cell : Any(ring!, Tile) ? Tile : 0;
            if (step == 0) { Emit(poly); return; }
            for (int x = F(x0, step); x <= F(x1, step); x++)
                for (int y = F(y0, step); y <= F(y1, step); y++)
                {
                    var q = Clip(Clip(Clip(Clip(poly, 0, x * (double)step, 1), 0, (x + 1.0) * step, -1), 1, y * (double)step, 1), 1, (y + 1.0) * step, -1);
                    if (q.Count >= 3) Emit(q);
                }
        }
        static List<(V3 p, Vector3 n)> Clip(List<(V3 p, Vector3 n)> s, int axis, double at, int keep)
        {
            var r = new List<(V3, Vector3)>(s.Count + 1);
            double D(V3 p) => ((axis == 0 ? p.X : p.Y) - at) * keep;
            for (int i = 0; i < s.Count; i++)
            {
                var u = s[i]; var w = s[(i + 1) % s.Count]; double du = D(u.p), dw = D(w.p);
                if (du >= 0) r.Add(u);
                if (du > 0 && dw < 0 || du < 0 && dw > 0)
                {
                    // the same point whichever of the two triangles sharing the edge is cut
                    if (du > 0) { (u, w) = (w, u); (du, dw) = (dw, du); }
                    double f = du / (du - dw);
                    r.Add((u.p + (w.p - u.p) * f, Vector3.Lerp(u.n, w.n, (float)f)));
                }
            }
            return r;
        }
        void Emit(List<(V3 p, Vector3 n)> q)
        {
            double cx = q.Average(k => k.p.X), cy = q.Average(k => k.p.Y);
            var cellK = ((int)Math.Floor(cx / Cell), (int)Math.Floor(cy / Cell)); var tileK = ((int)Math.Floor(cx / Tile), (int)Math.Floor(cy / Tile));
            string mat; TileMesh tile; Func<V3, Vector2> uv;
            if (near!.Contains(cellK)) { mat = mats.Ground(cellK, Cell, NearPx, pl); tile = TileOf("Ground", tileK.Item1, tileK.Item2, Tile, 0); uv = p => new((float)(p.X / Cell - cellK.Item1), (float)(p.Y / Cell - cellK.Item2)); }
            else if (ring!.Contains(tileK)) { mat = mats.Ground(tileK, Tile, RingPx, pl); tile = TileOf("Ground", tileK.Item1, tileK.Item2, Tile, 0); uv = p => new((float)(p.X / Tile - tileK.Item1), (float)(p.Y / Tile - tileK.Item2)); }
            else { mat = mats.FarGround(); tile = TileOf("Far", (int)Math.Floor(cx / FarTile), (int)Math.Floor(cy / FarTile), FarTile, 0); uv = p => mats.GroundUv(pl, p); }
            var sec = tile.Sec(mat);
            int V((V3 p, Vector3 n) k)
            {
                var vt = new TcMesh.Vtx
                {
                    P = new Vector3((float)(k.p.X * 100 - tile.Origin.X), (float)(k.p.Y * 100 - tile.Origin.Y), (float)(k.p.Z * 100)),
                    N = Vector3.Normalize(k.n), U0 = uv(k.p), Color = 0xFFFFFFFF,
                };
                if (gmap!.TryGetValue((sec, vt.P), out int o)) return o;
                sec.V.Add(vt);
                return gmap[(sec, vt.P)] = sec.V.Count - 1;
            }
            int i0 = V(q[0]);
            for (int i = 1; i + 1 < q.Count; i++)
            {
                int i1 = V(q[i]), i2 = V(q[i + 1]);
                if (i0 != i1 && i1 != i2 && i0 != i2) { sec.I.Add(i0); sec.I.Add(i1); sec.I.Add(i2); }
            }
        }
        gmap = null;

        // ---- paint and write -------------------------------------------------------------------------------------------
        mats.PaintAll(rep);
        var writer = new TcMesh(legacy);
        var done = new ConcurrentBag<(TileMesh t, string path)>();
        long nv = 0, ni = 0;
        Parallel.ForEach(tiles.Values.Where(t => t.Sections.Values.Any(s => s.I.Count > 0)), new ParallelOptions { MaxDegreeOfParallelism = 8 }, t =>
        {
            // heights about the tile's own middle, so its bounds sit on it
            float z = t.Sections.Values.SelectMany(s => s.V).Average(v => v.P.Z);
            z = MathF.Round(z / 100) * 100;
            foreach (var s in t.Sections.Values)
            {
                var sp = CollectionsMarshal.AsSpan(s.V);
                foreach (ref var v in sp) v.P.Z -= z;
                Finish(s);
                Interlocked.Add(ref nv, s.V.Count); Interlocked.Add(ref ni, s.I.Count);
            }
            t.Origin = t.Origin with { Z = z };
            var path = $"{packageRoot}/Mesh/{t.Name}";
            writer.Write(outRoot, path, t.Sections.Values.ToList());
            foreach (var s in t.Sections.Values) { s.V.Clear(); s.V.TrimExcess(); s.I.Clear(); s.I.TrimExcess(); }
            done.Add((t, path));
        });
        rep["meshes"] = $"{done.Count} tiles, {nv} vertices, {ni / 3} triangles";
        rep["materials"] = mats.Report();
        Console.WriteLine($"tc visuals: {rep["meshes"]}");

        // ---- actors --------------------------------------------------------------------------------------------------------
        int level = Enumerable.Range(0, cell.ExportCount).Single(e => cell.ExportName(e) == "PersistentLevel" && cell.ExportClass(e) == "Level");
        int before = cell.ExportCount;
        var order = done.OrderBy(d => d.t.Name, StringComparer.Ordinal).ToList();
        var specs = order.Select(d => new ActorClone.Spec(GameProps.PropCell, GameProps.PropActor, d.t.Origin, 0, d.t.Name, RootMesh: d.path, NoPhysics: true,
            RootValues: d.t.DrawCm > 0 ? new() { ["LDMaxDrawDistance"] = BitConverter.GetBytes(d.t.DrawCm), ["CachedMaxDrawDistance"] = BitConverter.GetBytes(d.t.DrawCm) } : null)).ToList();
        ActorClone.Run(cell, specs, new ActorClone.Sources(cellsDir, provider));
        int holder = Enumerable.Range(before, cell.ExportCount - before).First(e => cell.ExportOuter(e) == level + 1);
        rep["instances"] = Instances(cell, holder, ir, pl, route, provider, grassDensity);
        return rep;
    }

    static uint Bgra(Vector4 c)
    {
        static uint B(float f) => (uint)Math.Clamp(MathF.Round(f * 255), 0, 255);
        return B(c.Z) | B(c.Y) << 8 | B(c.X) << 16 | B(c.W) << 24;
    }

    /// Tangents from UV0, and UVs moved by whole repeats towards zero.
    static void Finish(TcMesh.Section s)
    {
        var v = CollectionsMarshal.AsSpan(s.V);
        if (v.Length == 0) return;
        Vector2 lo0 = new(float.MaxValue), lo1 = lo0;
        foreach (ref var x in v) { lo0 = Vector2.Min(lo0, x.U0); lo1 = Vector2.Min(lo1, x.U1); }
        lo0 = new(MathF.Floor(lo0.X), MathF.Floor(lo0.Y)); lo1 = new(MathF.Floor(lo1.X), MathF.Floor(lo1.Y));
        var t = new Vector3[v.Length]; var b = new Vector3[v.Length];
        for (int i = 0; i + 2 < s.I.Count; i += 3)
        {
            int i0 = s.I[i], i1 = s.I[i + 1], i2 = s.I[i + 2];
            Vector3 e1 = v[i1].P - v[i0].P, e2 = v[i2].P - v[i0].P; Vector2 d1 = v[i1].U0 - v[i0].U0, d2 = v[i2].U0 - v[i0].U0;
            float det = d1.X * d2.Y - d2.X * d1.Y;
            if (MathF.Abs(det) < 1e-12f) continue;
            Vector3 tt = (e1 * d2.Y - e2 * d1.Y) / det, bb = (e2 * d1.X - e1 * d2.X) / det;
            t[i0] += tt; t[i1] += tt; t[i2] += tt; b[i0] += bb; b[i1] += bb; b[i2] += bb;
        }
        for (int i = 0; i < v.Length; i++)
        {
            ref var x = ref v[i];
            x.U0 -= lo0; x.U1 -= lo1;
            var tt = t[i] - x.N * Vector3.Dot(x.N, t[i]);
            if (!(tt.LengthSquared() > 1e-12f)) tt = Vector3.Cross(MathF.Abs(x.N.Z) < 0.9f ? Vector3.UnitZ : Vector3.UnitX, x.N);
            tt = Vector3.Normalize(tt);
            x.T = new Vector4(tt, Vector3.Dot(Vector3.Cross(x.N, tt), b[i]) < 0 ? -1 : 1);
        }
    }

    // ---- the game's grass, pebbles and trees -------------------------------------------------------------------------------

    const float ScatterReachM = 100; const int ScatterTile = 512;

    /// Plants whose own material takes its colour from the ground under them (a runtime virtual texture only the game's own
    /// levels have: without it they are black) and what stands in: the material of a relative with the same pictures, or
    /// another plant of the size.
    static readonly Dictionary<string, (string mesh, string material)> GroundTinted = new()
    {
        ["/Game/Foliage/GroundCover/WildGrass/SM_WildGrass01"] = ("", "/Game/Foliage/GroundCover/WildGrass/MI_WildGrass02"),
        ["/Game/Foliage/GroundCover/WildGrass/SM_WildGrass01Wide"] = ("", "/Game/Foliage/GroundCover/WildGrass/MI_WildGrass02"),
        ["/Game/Foliage/GroundCover/WildGrass/SM_WildGrassElatia01Wide"] = ("", "/Game/Foliage/GroundCover/WildGrass/MI_WildGrass02"),
        ["/Game/Foliage/GroundCover/Ribwort/SM_Ribwort_01"] = ("/Game/Foliage/GroundCover/Greece/GrassClump/SM_GrassClump_01", "/Game/Foliage/GroundCover/Greece/GrassClump/MI_GrassClump02"),
    };

    static bool InGame(DefaultFileProvider p, string path) => path.StartsWith("/Game/") && p.Files.ContainsKey("acr/Content/" + path["/Game/".Length..] + ".uasset");

    /// Does this material (its nearest parent that says so) take its colour from the ground?
    static bool TintedByGround(CUE4Parse.UE4.Assets.Exports.Material.UMaterialInterface? m)
    {
        for (int i = 0; i < 12 && m is CUE4Parse.UE4.Assets.Exports.Material.UMaterialInstanceConstant mi; i++)
        {
            foreach (var s in mi.StaticParameters?.StaticSwitchParameters ?? [])
                if (s.bOverride && s.Name == "UseRVTBaseColor") return s.Value;
            m = mi.Parent?.Load() as CUE4Parse.UE4.Assets.Exports.Material.UMaterialInterface;
        }
        return false;
    }

    /// The materials a mesh's slots are given (null: its own; [] none of them; null list: leave the plant out).
    static List<string?>? SlotMaterials(DefaultFileProvider p, string mesh, JsonNode set, SortedSet<string> notes)
    {
        T? Load<T>(string path) where T : CUE4Parse.UE4.Assets.Exports.UObject => p.LoadPackageObject($"acr/Content/{path["/Game/".Length..]}.{path[(path.LastIndexOf('/') + 1)..]}") as T;
        var own = Load<CUE4Parse.UE4.Assets.Exports.StaticMesh.UStaticMesh>(mesh)?.StaticMaterials ?? [];
        var given = (set["materials"] as JsonArray)?.Select(x => x?.GetValue<string>()).ToList() ?? [];
        var res = new List<string?>();
        for (int i = 0; i < own.Length; i++)
        {
            string? g = i < given.Count ? given[i] : null;
            if (g is not null && (!InGame(p, g) || TintedByGround(Load<CUE4Parse.UE4.Assets.Exports.Material.UMaterialInterface>(g)))) g = null;
            if (g is null && TintedByGround(own[i].MaterialInterface?.Load() as CUE4Parse.UE4.Assets.Exports.Material.UMaterialInterface))
            {
                if (GroundTinted.TryGetValue(mesh, out var s) && s.mesh == "" && InGame(p, s.material)) g = s.material;
                else { notes.Add($"{mesh}: coloured by the ground, left out"); return null; }
            }
            res.Add(g);
        }
        return res.Any(x => x is not null) ? res : [];
    }

    /// InstancedStaticMeshComponents (Movable, no collision) as further components of a copied actor, one per mesh and tile.
    static JsonNode Instances(LegacyPackage cell, int actor, StageBuild.Ir ir, StageBuild.Placement pl, RoadDistance route, DefaultFileProvider provider, double density)
    {
        var maps = provider.MappingsForGame!;
        var schema = maps.Types["InstancedStaticMeshComponent"]; var body = maps.Types["BodyInstance"];
        int I(string n) => UnvWalker.IndexOf(schema, n) is >= 0 and var i ? i : throw new InvalidDataException($"InstancedStaticMeshComponent has no {n}");
        int engine = cell.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, ("/Script/Engine", 0));
        int cls = cell.FindOrAddImport(("/Script/CoreUObject", 0), ("Class", 0), engine, ("InstancedStaticMeshComponent", 0));
        int cdo = cell.FindOrAddImport(("/Script/Engine", 0), ("InstancedStaticMeshComponent", 0), engine, ("Default__InstancedStaticMeshComponent", 0));
        var rep = new JsonObject(); int comps = 0;
        var rnd = new Random(1); var notes = new SortedSet<string>();
        foreach (var kind in new[] { "grass", "pebbles", "trees" })
        {
            var sets = Scatter.Load(ir.Dir, kind);
            if (sets is null) continue;
            long total = 0, kept = 0; var missing = new SortedSet<string>();
            foreach (var g in sets.GroupBy(s => GroundTinted.TryGetValue(s.Mesh, out var other) && other.mesh != "" && InGame(provider, other.mesh) ? other.mesh : s.Mesh))
            {
                if (!g.Key.StartsWith("/Game/") || !provider.Files.ContainsKey("acr/Content/" + g.Key["/Game/".Length..] + ".uasset")) { missing.Add(g.Key); continue; }
                var first = g.FirstOrDefault(s => s.Mesh == g.Key);
                var slots = SlotMaterials(provider, g.Key, first?.Json ?? new JsonObject { ["materials"] = new JsonArray(GroundTinted[g.First().Mesh].material) }, notes);
                if (slots is null) continue;
                var byTile = new Dictionary<(int, int), List<(V3 p, float yaw, float scale)>>();
                foreach (var it in g.SelectMany(s => s.Items))
                {
                    total++;
                    var p = pl.ToUe([it.X, it.Y, it.Z]);
                    if (kind != "trees")
                    {
                        float d = route.At((float)(p.X / 100), (float)(p.Y / 100), ScatterReachM);
                        if (d > ScatterReachM) continue;
                        // as laid out by the road, thinner where it is only seen from afar
                        double keep = density * (d < 15 ? 1 : d < 40 ? 0.6 : 0.3);
                        if (keep < 1 && rnd.NextDouble() > keep) continue;
                    }
                    var k = ((int)Math.Floor(p.X / 100 / ScatterTile), (int)Math.Floor(p.Y / 100 / ScatterTile));
                    if (!byTile.TryGetValue(k, out var l)) byTile[k] = l = new();
                    l.Add((p, (float)GameProps.YawUe(pl, Math.Cos(it.Yaw), Math.Sin(it.Yaw)), it.Scale));
                    kept++;
                }
                int pk = cell.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (g.Key, 0));
                int mesh = cell.FindOrAddImport(("/Script/Engine", 0), ("StaticMesh", 0), pk, (g.Key[(g.Key.LastIndexOf('/') + 1)..], 0));
                var over = slots.Select(m => m is null ? 0 : cell.FindOrAddImport(("/Script/Engine", 0), ("MaterialInstanceConstant", 0),
                    cell.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (m, 0)), (m[(m.LastIndexOf('/') + 1)..], 0))).ToArray();
                float c0 = g.Max(s => s.CullStartCm), c1 = g.Max(s => s.CullEndCm);
                if (kind == "trees" && c1 <= 0) { c0 = 180000; c1 = 200000; }
                foreach (var (_, l) in byTile.OrderBy(x => x.Key))
                {
                    var o = new V3(Math.Round(l.Average(x => x.p.X)), Math.Round(l.Average(x => x.p.Y)), Math.Round(l.Average(x => x.p.Z)));
                    var vals = new SortedDictionary<int, byte[]>
                    {
                        [I("InstancingRandomSeed")] = BitConverter.GetBytes(comps + 1),
                        [I("InstanceStartCullDistance")] = BitConverter.GetBytes((int)c0), [I("InstanceEndCullDistance")] = BitConverter.GetBytes((int)c1),
                        [I("StaticMesh")] = BitConverter.GetBytes(mesh), [I("Mobility")] = [2],
                        [I("RelativeLocation")] = [.. BitConverter.GetBytes(o.X), .. BitConverter.GetBytes(o.Y), .. BitConverter.GetBytes(o.Z)],
                    };
                    if (kind == "pebbles") vals[I("CastShadow")] = [0];
                    if (over.Length > 0) vals[I("OverrideMaterials")] = [.. BitConverter.GetBytes(over.Length), .. over.SelectMany(BitConverter.GetBytes)];
                    using (var bs = new MemoryStream())
                    {
                        var bw = new BinaryWriter(bs);
                        Unv.WriteHeader(bw, new[] { new Unv.Slot(UnvWalker.IndexOf(body, "CollisionEnabled"), true), new Unv.Slot(UnvWalker.IndexOf(body, "CollisionProfileName"), false) }.OrderBy(x => x.Index).ToList());
                        bw.Write(cell.AddExportName("NoCollision")); bw.Write(0); bw.Flush();
                        vals[I("BodyInstance")] = bs.ToArray();
                    }
                    using var ms = new MemoryStream(l.Count * 128 + 512);
                    var w = new BinaryWriter(ms);
                    Unv.WriteHeader(w, vals.Keys.Select(k => new Unv.Slot(k, false)).ToList());
                    foreach (var v in vals.Values) w.Write(v);
                    // native data as the host level's own instanced meshes have it: guid flag, the static mesh component's 16
                    // bytes, two flags, the instances, no custom data
                    w.Write(Convert.FromHexString("00000000000000000000000001000000000000000100000001000000"));
                    w.Write(128); w.Write(l.Count);
                    foreach (var (p, yaw, scale) in l)
                    {
                        double r = yaw * Math.PI / 180, c = Math.Cos(r) * scale, s = Math.Sin(r) * scale;
                        w.Write(c); w.Write(s); w.Write(0.0); w.Write(0.0);
                        w.Write(-s); w.Write(c); w.Write(0.0); w.Write(0.0);
                        w.Write(0.0); w.Write(0.0); w.Write((double)scale); w.Write(0.0);
                        w.Write(p.X - o.X); w.Write(p.Y - o.Y); w.Write(p.Z - o.Z); w.Write(1.0);
                    }
                    w.Write(4); w.Write(0); w.Write(0);
                    w.Flush();
                    cell.AddExport(cls, cdo, actor + 1, "AcrXsInstances", 8, ms.ToArray(), [], [mesh, .. over.Where(m => m != 0).Distinct()], [cls, cdo], [actor + 1], nameNumber: ++comps);
                }
            }
            rep[kind] = $"{kept} of {total}" + (missing.Count > 0 ? $"; not in this game version: {string.Join(", ", missing)}" : "");
            Console.WriteLine($"tc visuals: {kind} {rep[kind]}");
        }
        rep["components"] = comps;
        if (notes.Count > 0) { rep["notes"] = new JsonArray(notes.Select(n => (JsonNode)n!).ToArray()); foreach (var n in notes) Console.WriteLine($"tc visuals: {n}"); }
        return rep;
    }

    // ---- materials ----------------------------------------------------------------------------------------------------------

    internal sealed class Materials
    {
        const string MaskedTpl = "/Game/Props/Walls/ChainlinkFenceA/MI_ChainlinkFenceANet";
        const string AsphaltTpl = "/Game/Environments/AlsaceS4Saverne/AsphaltMaterial/MI_SaverneAsphalt1";

        public delegate void UvMap(Vector2 uv0, Vector2 uv1, out Vector2 u0, out Vector2 u1);
        public sealed record Mat(string Kind, string Path, float LiftCm, bool UpNormals, UvMap Uv);

        readonly Dr2Materials _d; readonly Toml _cfg; readonly string _legacy, _out, _root, _dir;
        readonly Dictionary<string, JsonNode> _json; readonly Dictionary<string, Mat> _info = new(); readonly Dictionary<string, string> _made = new();
        readonly Dictionary<string, Dds> _dds = new();
        readonly List<(string name, (int x, int y) k, int size, int px, StageBuild.Placement pl)> _paint = new();
        readonly SortedDictionary<string, int> _count = new();
        readonly double[] _uv; readonly byte[] _ground; readonly int _gw, _gh;
        readonly SortedSet<string> _notes = new();

        public Materials(Toml cfg, StageBuild.Ir ir, string legacy, string outRoot, string packageRoot)
        {
            _cfg = cfg; _legacy = legacy; _out = outRoot; _root = packageRoot; _dir = ir.Dir;
            _d = new Dr2Materials(cfg, ir.Dir, legacy, outRoot, packageRoot);
            var j = JsonNode.Parse(File.ReadAllText(System.IO.Path.Combine(ir.Dir, "render", "visual.materials.json")))!;
            _json = (j as JsonArray ?? j["materials"]!.AsArray()).ToDictionary(m => m!["name"]!.GetValue<string>(), m => m!);
            var g = JsonNode.Parse(File.ReadAllText(System.IO.Path.Combine(ir.Dir, "render", "ground.json")))!;
            _gw = g["w"]!.GetValue<int>(); _gh = g["h"]!.GetValue<int>(); _uv = g["uv"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
            _ground = File.ReadAllBytes(System.IO.Path.Combine(ir.Dir, "render", System.IO.Path.GetFileName(g["file"]!.GetValue<string>())));
            if (_ground.Length != _gw * _gh * 4) throw new InvalidDataException("ground.rgba: not the size ground.json says");
        }

        public JsonObject Report() => new()
        {
            ["by_kind"] = new JsonObject(_count.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value))),
            ["notes"] = new JsonArray(_notes.Select(n => (JsonNode)n).ToArray()), ["textures"] = _d.TextureCount, ["texture_mb"] = Math.Round(_d.TextureBytes / 1e6),
        };

        static void Plain(Vector2 a, Vector2 b, out Vector2 u0, out Vector2 u1) { u0 = a; u1 = default; }
        static void Both(Vector2 a, Vector2 b, out Vector2 u0, out Vector2 u1) { u0 = a; u1 = b; }

        string DdsFile(string name)
        {
            if (name.StartsWith("linear:")) name = name[7..];
            if (name.IndexOfAny(['/', '\\', ':']) >= 0) throw new InvalidDataException($"texture name {name}");
            return System.IO.Path.Combine(_dir, "textures", name + ".dds");
        }
        bool Has(string? name) => name is not null && File.Exists(DdsFile(name)) && Load(name) is not null;
        Dds? Load(string name)
        {
            if (_dds.TryGetValue(name, out var d)) return d;
            try { return _dds[name] = new Dds(DdsFile(name)); } catch (NotSupportedException e) { _notes.Add($"{name}: {e.Message}"); return null; }
        }

        public Mat Info(string name)
        {
            if (_info.TryGetValue(name, out var known)) return known;
            var j = _json[name]; string kind = j["kind"]!.GetValue<string>(), tex = j["texture"]?.GetValue<string>() ?? "";
            // (no picture, a plain colour)
            if (tex == "" && Val("color", j) is { Length: >= 3 } c0)
                return _info[name] = new(kind, SimpleFlat(c0), 0, false, Plain);
            _count[kind] = _count.GetValueOrDefault(kind) + 1;
            string? normal = j["normal"]?.GetValue<string>(); if (!Has(normal)) normal = null;
            double[]? Val(string k, JsonNode? of = null) => ((of ?? j["values"])?[k] as JsonArray)?.Select(v => v!.GetValue<double>()).ToArray();
            string? stock = (j["stock_road"] as JsonObject)?["material"]?.GetValue<string>();
            Mat m;
            switch (kind)
            {
                case "terrain9": m = new(kind, "", 0, false, Plain); break;
                case "road" when stock is not null && stock.StartsWith("/Game/"): m = new(kind, stock, 0, false, Both); break;
                case "road" when Has(tex): m = new(kind, Asphalt(tex, (j["textures"] as JsonObject)?["roadnormal"]?.GetValue<string>(), Val("Base_Tint")), 0, false, Both); break;
                case "roadside" or "gravelside":
                {
                    float along = (float)(j["road_v_m"]?.GetValue<double>() ?? 12) / VergeLengthM;
                    bool gravel = kind == "gravelside";
                    m = new(kind, Verge(gravel ? "gravel" : tex, gravel), 0, false, (Vector2 a, Vector2 b, out Vector2 u0, out Vector2 u1) => { u0 = new(a.X, b.Y * along); u1 = default; });
                    break;
                }
                case "masked" or "line" or "decal" or "foliage" when Has(tex) && Load(tex)!.Format is Dds.Fmt.BC3 or Dds.Fmt.BC7:
                    m = new(kind, Masked(tex, normal), kind == "line" ? 1f : kind == "decal" ? 1.5f : 0, j["normals"]?.GetValue<string>() == "up", Plain); break;
                case "water": m = new(kind, Simple(tex, null, water: true), 0, false, Plain); break;
                default: m = new(kind, Simple(tex, normal, false), kind == "line" ? 1f : kind == "decal" ? 1.5f : 0, j["normals"]?.GetValue<string>() == "up", Plain); break;
            }
            return _info[name] = m;
        }

        // a non power of two or not decodable size stays as it is: the game takes any block size without streaming
        string Tex(string name, bool linear = false)
        {
            var d = Load(name)!;
            return _d.Texture((linear ? "l_" : "") + (name.StartsWith("linear:") ? name[7..] : name), d.Format, linear, d.Width, d.Height, d.Mips);
        }

        string Simple(string tex, string? normal, bool water)
        {
            string key = $"s_{tex}|{normal}|{water}";
            if (_made.TryGetValue(key, out var p)) return p;
            string col = Has(tex) ? Tex(tex) : Flat("missing", 128, 128, 128, false);
            if (!Has(tex)) _notes.Add($"{tex}: texture not usable, grey");
            string? n = normal is null ? null : Tex(normal, true);
            return _made[key] = _d.Mic("tc_" + tex + (normal is null ? "" : "_n") + (water ? "_w" : ""), col, water ? Flat("water_orm", 255, 40, 0, true) : null, n);
        }

        string SimpleFlat(double[] c)
        {
            var b = c.Take(3).Select(v => (byte)Math.Clamp(Math.Round(v * 255), 0, 255)).ToArray();
            string n = $"plain_{b[0]:x2}{b[1]:x2}{b[2]:x2}";
            return _made.TryGetValue(n, out var p) ? p : _made[n] = _d.Mic("tc_" + n, Flat(n, b[0], b[1], b[2], false), null, null);
        }

        string Flat(string name, byte r, byte g, byte b, bool linear)
        {
            var px = new byte[64];
            for (int i = 0; i < 16; i++) { px[i * 4] = r; px[i * 4 + 1] = g; px[i * 4 + 2] = b; px[i * 4 + 3] = 255; }
            return _d.Texture("tc_" + name, Dds.Fmt.BC1, linear, 4, 4, [Dds.EncodeBc1(px, 4, 4)]);
        }

        /// A copy of a game material instance under a name of the stage's own with its textures swapped (object name -> package).
        string Clone(string tpl, string name, Dictionary<string, string> textures, Action<LegacyPackage>? edit = null)
        {
            var pkg = new LegacyPackage(System.IO.Path.Combine(_legacy, "acr", "Content", tpl["/Game/".Length..].Replace('/', System.IO.Path.DirectorySeparatorChar) + ".uasset"));
            var path = $"{_root}/Mat/MI_{System.Text.RegularExpressions.Regex.Replace(name, "[^A-Za-z0-9_]", "_")}";
            void Rename(string from, string to)
            {
                int i = pkg.FindName(from); if (i < 0) throw new InvalidDataException($"{tpl}: name {from} not found");
                pkg.RenameName(i, to);
            }
            edit?.Invoke(pkg);
            foreach (var (old, tex) in textures)
            {
                int imp = Enumerable.Range(0, pkg.ImportCount).Single(i => pkg.ImportName(i) == old && pkg.ImportClassName(i) == "Texture2D");
                Rename(pkg.ImportName(-pkg.ImportOuter(imp) - 1), tex); Rename(old, tex[(tex.LastIndexOf('/') + 1)..]);
            }
            Rename(pkg.ExportName(0), path[(path.LastIndexOf('/') + 1)..]); Rename(pkg.PackageName, path); pkg.SetPackageName(path);
            pkg.SaveTo(System.IO.Path.Combine(_out, "acr", "Content", path["/Game/".Length..].Replace('/', System.IO.Path.DirectorySeparatorChar) + ".uasset"));
            return path;
        }

        string Masked(string tex, string? normal)
        {
            string key = $"m_{tex}|{normal}";
            if (_made.TryGetValue(key, out var p)) return p;
            return _made[key] = Clone(MaskedTpl, "tcm_" + tex + (normal is null ? "" : "_n"), new()
            {
                ["T_ChainlinkFenceA_B"] = Tex(tex), ["T_ChainlinkFenceA_L"] = Flat("masked_orm", 255, 217, 0, true),
                ["T_ChainlinkFenceA_N"] = normal is null ? FlatNormal() : Tex(normal, true),
            });
        }
        string FlatNormal() => _d.Texture("tc_flat_n", Dds.Fmt.BC5, true, 4, 4, [Dds.SolidBc5(128, 128)]);

        string Asphalt(string tex, string? normal, double[]? tint)
        {
            tint ??= [0.5, 0.5, 0.5, 0];
            string key = $"a_{tex}|{string.Join(",", tint)}";
            if (_made.TryGetValue(key, out var p)) return p;
            var t = new Dictionary<string, string> { ["T_AlsaceAsphalt1_C"] = Tex(tex) };
            if (Has(normal)) t["T_AlsaceAsphalt1_N"] = Tex(normal!, true);
            return _made[key] = Clone(AsphaltTpl, $"tca_{tex}_{_made.Count}", t, pkg =>
            {
                // the Base_Tint element of its vector parameters: {name, global parameter, index -1} then the colour
                var d = pkg.GetExportData(0); int n = pkg.FindName("Base_Tint");
                byte[] pat = [.. BitConverter.GetBytes(n), 0, 0, 0, 0, 2, 0xFF, 0xFF, 0xFF, 0xFF];
                int at = d.AsSpan().IndexOf(pat);
                if (n < 0 || at < 0 || d.AsSpan(at + 1).IndexOf(pat) >= 0) throw new InvalidDataException($"{AsphaltTpl}: Base_Tint not found once");
                for (int i = 0; i < 3; i++) BitConverter.GetBytes((float)tint[i]).CopyTo(d, at + pat.Length + i * 4);
                pkg.SetExportData(0, d);
            });
        }

        // ---- painted textures ---------------------------------------------------------------------------------------------

        const float VergeLengthM = 4;

        sealed record Img(byte[] Px, int W, int H, Vector3 Mean)
        {
            public Vector3 At(double u, double v)
            {
                u -= Math.Floor(u); v -= Math.Floor(v);
                int i = (Math.Min(H - 1, (int)(v * H)) * W + Math.Min(W - 1, (int)(u * W))) * 4;
                return new Vector3(Px[i], Px[i + 1], Px[i + 2]);
            }
        }
        readonly Dictionary<string, Img> _img = new();
        Img Image(string name, int max = 1024)
        {
            if (_img.TryGetValue(name, out var r)) return r;
            var d = Load(name) ?? throw new InvalidDataException($"{name}: not usable");
            int m = Enumerable.Range(0, d.Mips.Count).First(i => d.MipWidth(i) <= max || i == d.Mips.Count - 1);
            var px = d.Decode(m) ?? throw new InvalidDataException($"{name}: not decodable");
            double a = 0, b = 0, c = 0; int n = px.Length / 4;
            for (int i = 0; i < px.Length; i += 4) { a += px[i]; b += px[i + 1]; c += px[i + 2]; }
            return _img[name] = new Img(px, d.MipWidth(m), d.MipHeight(m), new((float)(a / n), (float)(b / n), (float)(c / n)));
        }

        static float Hash(int x, int y) { uint h = (uint)(x * 374761393 + y * 668265263); h = (h ^ (h >> 13)) * 1274126177; return ((h ^ (h >> 16)) & 0xFFFF) / 65535f; }
        static float Noise(float x, float y, int wrapY)
        {
            int xi = (int)MathF.Floor(x), yi = (int)MathF.Floor(y); float fx = x - xi, fy = y - yi; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
            float H(int a, int b) => Hash(a, wrapY > 0 ? ((b % wrapY) + wrapY) % wrapY : b);
            return (H(xi, yi) * (1 - fx) + H(xi + 1, yi) * fx) * (1 - fy) + (H(xi, yi + 1) * (1 - fx) + H(xi + 1, yi + 1) * fx) * fy;
        }

        string? _dirt, _rock, _grass;
        void Details()
        {
            var t = _json.Values.First(m => m["kind"]!.GetValue<string>() == "terrain9")["textures"]!;
            _dirt ??= t["m2"]!.GetValue<string>(); _rock ??= t["m4"]!.GetValue<string>(); _grass ??= t["m6"]!.GetValue<string>();
        }
        static readonly Vector3 GrassTone = new(84, 92, 48), DirtTone = new(112, 98, 74);

        /// The 2 m band beside a road: the road's own surface, then dirt, then grass, their borders uneven.
        string Verge(string tex, bool gravel)
        {
            string key = $"v_{tex}";
            if (_made.TryGetValue(key, out var p)) return p;
            Details();
            const int W = 512, H = 1024;
            var dirt = Image(_dirt!); var grass = Image(_grass!); var road = gravel || !Has(tex) ? null : Image(tex);
            var px = new byte[W * H * 4];
            Parallel.For(0, H, y =>
            {
                for (int x = 0; x < W; x++)
                {
                    float u = (x + 0.5f) / W, v = (y + 0.5f) / H, um = u * 2, vm = v * VergeLengthM;
                    float e = u + (Noise(um * 6, vm * 6, (int)(VergeLengthM * 6)) - 0.5f) * 0.25f + (Noise(um * 30, vm * 30, (int)(VergeLengthM * 30)) - 0.5f) * 0.15f;
                    var d = dirt.At(um / 2, vm / 2) / dirt.Mean * DirtTone;
                    var g = grass.At(um / 2, vm / 2) / grass.Mean * GrassTone;
                    var r = road is null ? d * 0.95f : road.At(um / 2, vm / 2);
                    float a = Math.Clamp((e - 0.16f) / 0.12f, 0, 1), b = Math.Clamp((e - 0.55f) / 0.25f, 0, 1);
                    Put(px, (y * W + x) * 4, Vector3.Lerp(Vector3.Lerp(r, d, a), g, b));
                }
            });
            return _made[key] = _d.Mic("tc_verge_" + tex, _d.Texture("tc_verge_" + tex, Dds.Fmt.BC1, false, W, H, Dds.Bc1Chain(px, W, H)));
        }

        static void Put(byte[] px, int i, Vector3 c)
        {
            px[i] = (byte)Math.Clamp(c.X, 0, 255); px[i + 1] = (byte)Math.Clamp(c.Y, 0, 255); px[i + 2] = (byte)Math.Clamp(c.Z, 0, 255); px[i + 3] = 255;
        }

        public Vector2 GroundUv(StageBuild.Placement pl, V3 ue)
        {
            var (x, z) = Stage(pl, ue.X, ue.Y);
            return new((float)(_uv[0] * x + _uv[1] * z + _uv[2]), (float)(_uv[3] * x + _uv[4] * z + _uv[5]));
        }
        static (double x, double z) Stage(StageBuild.Placement pl, double px, double pz)
        {
            double r = pl.ThetaDeg * Math.PI / 180, c = Math.Cos(r), s = Math.Sin(r), dx = px - pl.Tx, dz = pz - pl.Tz;
            return (c * dx - s * dz + pl.Cx, s * dx + c * dz + pl.Cz);
        }

        public string FarGround()
        {
            if (_made.TryGetValue("far", out var p)) return p;
            var px = new byte[_ground.Length];
            for (int i = 0; i < px.Length; i += 4) Put(px, i, Tone(new Vector3(_ground[i], _ground[i + 1], _ground[i + 2])));
            return _made["far"] = _d.Mic("tc_far", _d.Texture("tc_far", Dds.Fmt.BC1, false, _gw, _gh, Dds.Bc1Chain(px, _gw, _gh)));
        }

        /// The aerial picture's colours, taken towards what ground looks like from the road (less blue-green, less contrast).
        static Vector3 Tone(Vector3 c)
        {
            float l = c.X * 0.3f + c.Y * 0.59f + c.Z * 0.11f;
            var g = Vector3.Lerp(new Vector3(l), c, 0.85f);
            return Vector3.Lerp(g, new Vector3(88, 92, 58), 0.25f);
        }

        Vector3 GroundAt(double u, double v)
        {
            double x = Math.Clamp(u * _gw - 0.5, 0, _gw - 1.001), y = Math.Clamp(v * _gh - 0.5, 0, _gh - 1.001);
            int xi = (int)x, yi = (int)y; float fx = (float)(x - xi), fy = (float)(y - yi);
            Vector3 P(int a, int b) { int i = (b * _gw + a) * 4; return new(_ground[i], _ground[i + 1], _ground[i + 2]); }
            return Vector3.Lerp(Vector3.Lerp(P(xi, yi), P(xi + 1, yi), fx), Vector3.Lerp(P(xi, yi + 1), P(xi + 1, yi + 1), fx), fy);
        }

        public string Ground((int x, int y) k, int size, int px, StageBuild.Placement pl)
        {
            string name = $"tc_g{size}_{k.x}_{k.y}".Replace('-', 'm');
            if (_made.TryGetValue(name, out var p)) return p;
            _paint.Add((name, k, size, px, pl));
            // its texture is written by PaintAll, at this path
            return _made[name] = _d.Mic(name, $"{_root}/Tex/T_{name}");
        }

        public void PaintAll(JsonObject rep)
        {
            if (_paint.Count == 0) return;
            Details();
            var dirt = Image(_dirt!); var grass = Image(_grass!);
            var t = _json.Values.First(m => m["kind"]!.GetValue<string>() == "terrain9")["world_masks"]!;
            var muv = t["uv"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
            (byte[] d, int w, int h) Mask(string n)
            {
                var a = t[n]!; int w = a["w"]!.GetValue<int>(), h = a["h"]!.GetValue<int>();
                var d = File.ReadAllBytes(System.IO.Path.Combine(_dir, "render", System.IO.Path.GetFileName(a["file"]!.GetValue<string>())));
                return d.Length == w * h * 4 ? (d, w, h) : throw new InvalidDataException($"mask {n}: not {w}x{h}");
            }
            var A = Mask("a"); var B = Mask("b");
            static float At((byte[] d, int w, int h) m, double u, double v, int ch)
            {
                double x = Math.Clamp(u * m.w - 0.5, 0, m.w - 1.001), y = Math.Clamp(v * m.h - 0.5, 0, m.h - 1.001); int xi = (int)x, yi = (int)y; float fx = (float)(x - xi), fy = (float)(y - yi);
                float P(int a, int b) => m.d[(b * m.w + a) * 4 + ch] / 255f;
                return (P(xi, yi) * (1 - fx) + P(xi + 1, yi) * fx) * (1 - fy) + (P(xi, yi + 1) * (1 - fx) + P(xi + 1, yi + 1) * fx) * fy;
            }
            var gate = new object();
            Parallel.ForEach(_paint, new ParallelOptions { MaxDegreeOfParallelism = Math.Max(2, Environment.ProcessorCount - 4) }, job =>
            {
                int n = job.px; var px = new byte[n * n * 4];
                for (int y = 0; y < n; y++)
                    for (int x = 0; x < n; x++)
                    {
                        double ux = (job.k.x + (x + 0.5) / n) * job.size, uy = (job.k.y + (y + 0.5) / n) * job.size;
                        var (sx, sz) = Stage(job.pl, ux, uy);
                        double u = muv[0] * sx + muv[1] * sz + muv[2], v = muv[3] * sx + muv[4] * sz + muv[5];
                        var sat = Tone(GroundAt(_uv[0] * sx + _uv[1] * sz + _uv[2], _uv[3] * sx + _uv[4] * sz + _uv[5]));
                        float green = At(A, u, v, 1), verge = Math.Max(At(B, u, v, 0), At(B, u, v, 1));
                        float w = Math.Clamp(Math.Max(green, verge) + (Noise((float)ux * 0.7f, (float)uy * 0.7f, 0) - 0.5f) * 0.6f, 0, 1);
                        // two repeats that do not line up, so the tiling does not show
                        Vector3 D(Img im) => (im.At(ux / 3.1, uy / 3.1) * 0.6f + im.At((ux * 0.8 + uy * 0.6) / 7.3, (uy * 0.8 - ux * 0.6) / 7.3) * 0.4f) / im.Mean;
                        var g = D(grass); var d = D(dirt);
                        // by the road the aerial picture shows the road itself: the grass's own tone there
                        var cg = Vector3.Lerp(sat, GrassTone, 0.35f + 0.45f * verge); var cd = Vector3.Lerp(sat, DirtTone, 0.4f);
                        Put(px, (y * n + x) * 4, Vector3.Lerp(d * cd, g * cg, w));
                    }
                var mips = Dds.Bc1Chain(px, n, n);
                lock (gate) _d.Texture(job.name, Dds.Fmt.BC1, false, n, n, mips);
            });
            rep["ground"] = $"{_paint.Count(x => x.size == Cell)} fine and {_paint.Count(x => x.size == Tile)} coarse ground pictures painted";
            Console.WriteLine($"tc visuals: {rep["ground"]}");
        }
    }

    /// The packages as written: every own package a mesh, material or the map section names is there, every other one is the
    /// game's; every actor made has its mesh.
    public static int Check(string root, string packageRoot, JsonNode rep, TextWriter w)
    {
        int failures = 0;
        void C(bool ok, string what) { w.WriteLine($"{(ok ? "PASS" : "FAIL")} {what}"); if (!ok) failures++; }
        string FileOf(string p) => Path.Combine(root, "acr", "Content", p["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar) + ".uasset");
        var own = Path.Combine(root, "acr", "Content", packageRoot["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar));
        var missing = new ConcurrentBag<string>(); int refs = 0;
        void Look(string file)
        {
            var pkg = new LegacyPackage(file);
            for (int i = 0; i < pkg.ImportCount; i++)
                if (pkg.ImportClassName(i) == "Package" && pkg.ImportName(i) is var n && n.StartsWith(packageRoot + "/"))
                { Interlocked.Increment(ref refs); if (!File.Exists(FileOf(n))) missing.Add(n); }
        }
        var files = new[] { "Mesh", "Mat" }.Select(d => Path.Combine(own, d)).Where(Directory.Exists).SelectMany(d => Directory.EnumerateFiles(d, "*.uasset")).ToList();
        Parallel.ForEach(files, Look);
        C(missing.IsEmpty, $"tc visuals: {files.Count} mesh and material packages, {refs} references to the stage's own packages, {missing.Count} missing {string.Join(", ", missing.Distinct().Take(5))}");
        var cell = new LegacyPackage(HostPaths.Resolve(root, HostPaths.Cell));
        var used = Enumerable.Range(0, cell.ImportCount).Where(i => cell.ImportClassName(i) == "Package").Select(cell.ImportName).Where(n => n.StartsWith(packageRoot + "/Mesh/")).ToHashSet();
        var made = Directory.EnumerateFiles(Path.Combine(own, "Mesh"), "*.uasset").Select(f => $"{packageRoot}/Mesh/{Path.GetFileNameWithoutExtension(f)}").ToHashSet();
        C(made.SetEquals(used), $"tc visuals: {made.Count} meshes made, {used.Count} placed in the map section");
        int comps = Enumerable.Range(0, cell.ExportCount).Count(e => cell.ExportClass(e) == "InstancedStaticMeshComponent" && cell.ExportName(e).StartsWith("AcrXsInstances"));
        C(comps == (rep["instances"]?["components"]?.GetValue<int>() ?? 0), $"tc visuals: {comps} instanced components");
        return failures;
    }

    /// tc-mesh-test --legacy <root> --out <dir>: the mesh template read, written back and compared; a small mesh written.
    public static int MeshTest(Options o)
    {
        var m = new TcMesh(o.Named["legacy"]);
        var a = new TcMesh.Section { Material = "/Game/Props/RallyProps/NoPublicSign/MI_NoPublicSignB" };
        var b = new TcMesh.Section { Material = "/Game/Props/Walls/ChainlinkFenceA/MI_ChainlinkFenceANet" };
        foreach (var (s, off) in new[] { (a, 0f), (b, 200f) })
        {
            foreach (var p in new[] { new Vector3(off, 0, 0), new(off + 100, 0, 0), new(off, 100, 0) })
                s.V.Add(new TcMesh.Vtx { P = p, N = Vector3.UnitZ, T = new(1, 0, 0, 1), U0 = new(p.X / 10, p.Y / 10), U1 = new(p.X / 100, 0), Color = 0xFF008000 });
            s.I.AddRange([0, 2, 1]);
        }
        float r = m.Write(o.Out!, "/Game/AcrXs/Test/SM_Test", [a, b]);
        Console.WriteLine($"template round trip: byte for byte; test mesh radius {r:0.0} cm");
        return 0;
    }
}
