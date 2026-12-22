using System.IO.Compression;
using System.Numerics;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace AcrRef;

/// tc-import --in <file.tcacr> --out <stage folder>: a .tcacr stage bundle (a plain zip holding a stage in the open
/// acrxs/stage-ir format) unpacked into a stage folder stage-build reads.
///   - only the files a build needs, each checked against the folder (no path outside it) and a size limit;
///   - the trees that can be hit (trees.json: capsules, collide) written into stage.json's `objects`, so their trunks
///     become colliders the same way every other stage's do.
internal static class TcImport
{
    const long MaxFile = 3L << 30, MaxTotal = 12L << 30;
    const string Root = "stage/";
    internal const double TreeReachM = 60;       // trunks further than this from the road get no collider

    public static int Run(Options o)
    {
        var src = o.Named["in"];
        var dir = Path.GetFullPath(o.Out ?? throw new ArgumentException("--out <dir> is required"));
        using var zip = ZipFile.OpenRead(src);
        var stage = zip.GetEntry(Root + "stage.json") ?? throw new InvalidDataException("not a stage bundle: it holds no stage/stage.json");
        JsonNode j;
        using (var s = stage.Open()) j = JsonNode.Parse(s)!;
        var schema = j["schema"]?.GetValue<string>();
        int version = j["version"]?.GetValue<int>() ?? 0;
        if (schema != "acrxs/stage-ir" || version != 2) throw new InvalidDataException($"stage format {schema} v{version}: only acrxs/stage-ir v2 is supported");

        Directory.CreateDirectory(dir);
        long total = 0; int n = 0;
        foreach (var e in zip.Entries)
        {
            if (e.FullName.EndsWith('/')) continue;
            string? rel = e.FullName.StartsWith(Root, StringComparison.Ordinal) ? e.FullName[Root.Length..]
                : e.FullName is "ui/preview.png" ? "menu/preview.png"
                : Path.GetFileName(e.FullName).Equals("licenses.txt", StringComparison.OrdinalIgnoreCase) ? "licenses.txt" : null;
            if (rel is null || rel == "stage.json") continue;
            if (Path.GetExtension(rel).ToLowerInvariant() is not (".json" or ".glb" or ".bin" or ".rgba" or ".dds" or ".png" or ".txt")) continue;
            var to = Path.GetFullPath(Path.Combine(dir, rel));
            if (!to.StartsWith(dir + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException($"{e.FullName}: outside the stage folder");
            if (e.Length > MaxFile || (total += e.Length) > MaxTotal) throw new InvalidDataException($"{e.FullName}: too large");
            Directory.CreateDirectory(Path.GetDirectoryName(to)!);
            if (!(File.Exists(to) && new FileInfo(to).Length == e.Length)) e.ExtractToFile(to, true);
            n++;
        }

        j["objects"] = Trees(dir, j, out int trunks);
        j["route_surface"] = RouteSurface(dir, j);
        File.WriteAllText(Path.Combine(dir, "stage.json"), j.ToJsonString());
        Console.WriteLine($"{j["name"]}: {n + 1} files, {total / 1e9:0.00} GB, {(double)j["length_m"]! / 1000:0.00} km, {trunks} tree trunks -> {dir}");
        return 0;
    }

    /// What the stage is driven on: metres (points 1 m apart) of the route between start and finish by the material under it.
    static JsonObject RouteSurface(string dir, JsonNode stage)
    {
        double from = 0, to = double.MaxValue;
        foreach (var t in stage["timing"]?.AsArray() ?? [])
            if (t!["type"]?.GetValue<string>() == "start") from = t["distance"]!.GetValue<double>();
            else if (t["type"]?.GetValue<string>() == "finish") to = t["distance"]!.GetValue<double>();
        var c = stage["centreline"]!.AsArray().Select(p => new Vector3(p![0]!.GetValue<float>(), p[1]!.GetValue<float>(), p[2]!.GetValue<float>())).ToList();
        var pts = new List<Vector3>(); double s = 0;
        for (int i = 0; i + 1 < c.Count; i++)
        {
            double l = Vector3.Distance(c[i], c[i + 1]);
            if (s >= from && s <= to && (pts.Count == 0 || Vector3.Distance(pts[^1], c[i]) >= 5)) pts.Add(c[i]);
            s += l;
        }
        var grid = new Dictionary<(int, int), List<int>>();
        for (int i = 0; i < pts.Count; i++)
        {
            var k = ((int)MathF.Floor(pts[i].X / 16), (int)MathF.Floor(pts[i].Z / 16));
            if (!grid.TryGetValue(k, out var l)) grid[k] = l = new();
            l.Add(i);
        }
        var best = new (float d, string m)[pts.Count]; Array.Fill(best, (2f, ""));
        long up = 0, down = 0;
        foreach (var p in new Glb(Path.Combine(dir, "collision.glb")).Primitives())
            for (int t = 0; t + 2 < p.Indices.Length; t += 3)
            {
                Vector3 V(uint i) => new(p.Positions[i * 3], p.Positions[i * 3 + 1], p.Positions[i * 3 + 2]);
                Vector3 a = V(p.Indices[t]), b = V(p.Indices[t + 1]), q = V(p.Indices[t + 2]);
                var fn = Vector3.Cross(b - a, q - a);
                if (p.Material != "wall" && fn.Length() > 1e-4f && MathF.Abs(fn.Y) > 0.5f * fn.Length()) { if (fn.Y > 0) up++; else down++; }
                Vector3 lo = Vector3.Min(a, Vector3.Min(b, q)), hi = Vector3.Max(a, Vector3.Max(b, q));
                for (int y = (int)MathF.Floor(lo.Z / 16); y <= (int)MathF.Floor(hi.Z / 16); y++)
                    for (int x = (int)MathF.Floor(lo.X / 16); x <= (int)MathF.Floor(hi.X / 16); x++)
                    {
                        if (!grid.TryGetValue((x, y), out var l)) continue;
                        foreach (int i in l)
                        {
                            var o = pts[i];
                            float d = (b.X - a.X) * (q.Z - a.Z) - (q.X - a.X) * (b.Z - a.Z);
                            if (MathF.Abs(d) < 1e-9f) continue;
                            float u = ((o.X - a.X) * (q.Z - a.Z) - (q.X - a.X) * (o.Z - a.Z)) / d, v = ((b.X - a.X) * (o.Z - a.Z) - (o.X - a.X) * (b.Z - a.Z)) / d;
                            if (u < 0 || v < 0 || u + v > 1) continue;
                            float dy = MathF.Abs(a.Y + u * (b.Y - a.Y) + v * (q.Y - a.Y) - o.Y);
                            if (dy < best[i].d) best[i] = (dy, p.Material);
                        }
                    }
            }
        // a surface facing down holds nothing up
        if (up < 100 * down) throw new InvalidDataException($"the ground faces down in places: {down} triangles of {up + down}");
        var r = new JsonObject();
        foreach (var g in best.GroupBy(x => x.m).OrderByDescending(g => g.Count())) r[g.Key == "" ? "none" : g.Key] = g.Count();
        return r;
    }

    static JsonObject Trees(string dir, JsonNode stage, out int trunks)
    {
        var templates = new JsonObject(); var instances = new JsonArray();
        trunks = 0;
        var res = new JsonObject { ["templates"] = templates, ["instances"] = instances };
        var set = Scatter.Load(dir, "trees");
        if (set is null) return res;
        var near = new RoadDistance(stage["centreline"]!.AsArray().Select(p => new Vector2(p![0]!.GetValue<float>(), p[2]!.GetValue<float>())));
        foreach (var g in set)
        {
            if (g.Json["capsules"] is not JsonArray { Count: > 0 } caps) continue;
            var shapes = new JsonArray();
            foreach (var c in caps)
            {
                // the mesh's own frame (UE: X, Y, Z up, cm) -> the stage's (X, Y up, Z), metres; the capsule stands on its
                // Z axis but for its rotation, which leans a trunk a few degrees: left out
                var ct = c!["center"]!.AsArray().Select(v => v!.GetValue<double>() / 100).ToArray();
                double r = c["radius"]!.GetValue<double>() / 100, len = c["length"]!.GetValue<double>() / 100;
                shapes.Add(new JsonObject
                {
                    ["kind"] = "cylinder", ["acr_wall"] = "PM_WallWoodTreeTrunks",
                    ["dimensions"] = new JsonObject { ["radius"] = r, ["height"] = len + 2 * r },
                    ["transform"] = new JsonObject { ["position"] = new JsonArray(ct[0], ct[2], ct[1]) },
                });
            }
            templates[g.Name] = new JsonObject { ["bodies"] = new JsonArray(new JsonObject { ["static"] = true, ["shapes"] = shapes }) };
            var hit = g.Json["collide"]?.AsArray().Select(v => v!.GetValue<int>()) ?? Enumerable.Range(0, g.Items.Length);
            foreach (int i in hit)
            {
                if (i < 0 || i >= g.Items.Length) continue;
                var it = g.Items[i];
                if (near.At(it.X, it.Z) > TreeReachM) continue;
                double h = -it.Yaw / 2;                  // about Y: +yaw turns X towards Z
                instances.Add(new JsonObject
                {
                    ["id"] = $"{g.Name}_{i}", ["template"] = g.Name,
                    ["transform"] = new JsonObject
                    {
                        ["position"] = new JsonArray(it.X, it.Y, it.Z),
                        ["rotation"] = new JsonArray(0.0, Math.Sin(h), 0.0, Math.Cos(h)),
                        ["scale"] = new JsonArray(it.Scale, it.Scale, it.Scale),
                    },
                });
                trunks++;
            }
        }
        return res;
    }
}

/// Distance (m) in plan to a route, from a grid of its points.
internal sealed class RoadDistance
{
    const float Cell = 64;
    readonly Dictionary<(int, int), List<Vector2>> _g = new();
    public RoadDistance(IEnumerable<Vector2> route)
    {
        Vector2? prev = null;
        foreach (var p in route)
        {
            int n = prev is { } a ? Math.Max(1, (int)MathF.Ceiling(Vector2.Distance(a, p) / 3)) : 1;
            for (int i = 1; i <= n; i++)
            {
                var q = prev is { } b ? Vector2.Lerp(b, p, (float)i / n) : p;
                var k = ((int)MathF.Floor(q.X / Cell), (int)MathF.Floor(q.Y / Cell));
                if (!_g.TryGetValue(k, out var l)) _g[k] = l = new();
                l.Add(q);
            }
            prev = p;
        }
    }

    /// The distance, or float.MaxValue beyond `max` (up to 3 cells).
    public float At(float x, float y, float max = 128)
    {
        int cx = (int)MathF.Floor(x / Cell), cy = (int)MathF.Floor(y / Cell), r = Math.Min(3, (int)MathF.Ceiling(max / Cell));
        float best = float.MaxValue;
        for (int j = -r; j <= r; j++)
            for (int i = -r; i <= r; i++)
                if (_g.TryGetValue((cx + i, cy + j), out var l))
                    foreach (var q in l) { float dx = q.X - x, dy = q.Y - y; best = MathF.Min(best, dx * dx + dy * dy); }
        return best == float.MaxValue ? best : MathF.Sqrt(best);
    }
}

/// render/<kind>.json + .bin: scattered game meshes (x, y, z m, yaw rad, scale per instance, the sets in turn).
internal static class Scatter
{
    public readonly record struct Item(float X, float Y, float Z, float Yaw, float Scale);
    public sealed record Set(string Name, string Mesh, JsonNode Json, Item[] Items, float CullStartCm, float CullEndCm);

    public static List<Set>? Load(string dir, string kind)
    {
        var f = Path.Combine(dir, "render", kind + ".json");
        if (!File.Exists(f)) return null;
        var j = JsonNode.Parse(File.ReadAllText(f))!;
        var file = Path.Combine(dir, "render", Path.GetFileName(j["file"]!.GetValue<string>()));
        var items = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, Item>(File.ReadAllBytes(file));
        var res = new List<Set>();
        int at = 0;
        foreach (var s in j["sets"]!.AsArray())
        {
            int n = s!["count"]!.GetValue<int>();
            if (at + n > items.Length) throw new InvalidDataException($"{kind}: more instances listed than {file} holds");
            var cull = s["cull"]?.AsArray().Select(v => v!.GetValue<float>()).ToArray();
            res.Add(new Set(s["name"]!.GetValue<string>(), s["mesh"]!.GetValue<string>(), s, items.Slice(at, n).ToArray(),
                cull?[0] ?? j["start_cull_cm"]?.GetValue<float>() ?? 0, cull?[1] ?? j["end_cull_cm"]?.GetValue<float>() ?? 0));
            at += n;
        }
        return res;
    }
}

internal static partial class Pacenotes
{
    /// The words the game's own token table has (its row names), read from the player's game.
    public static HashSet<string> KnownTokens(Options o)
    {
        using var p = Program.Open(o);
        var t = p.LoadPackageObject<CUE4Parse.UE4.Assets.Exports.Engine.UDataTable>("acr/Content/Data/Pacenote/Config/DT_PacenoteTokens_EA.DT_PacenoteTokens_EA");
        return t.RowMap.Keys.Select(k => k.Text).ToHashSet(StringComparer.Ordinal);
    }
}