using System.Numerics;
using System.Text.Json.Nodes;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets.Exports.StaticMesh;

namespace AcrRef;

/// stagegen (w2-stock-meshes.patch): the game's own meshes drawn on the visuals mesh where the stage folder asks for
/// them (render/stock_meshes.json: its trees, /Game/Foliage/...), with the game's own materials. Each instance copies
/// the LOD it asks for (clamped to the mesh's LODs), scaled to its height_m and placed by its transform, into one
/// section per material instance. Nothing of the game is written but these vertices and references to its materials.
/// The ids of every instance drawn this way are returned, so VisualObjects leaves out what stagegen drew for them
/// (its own tree meshes, the trunk proxy); an instance whose mesh does not load keeps stagegen's.
internal static class StockMeshes
{
    sealed record Lod(Vector3[] Pos, Vector2[] Uv0, Vector2[] Uv1, uint[] Idx, List<(int first, int tris, string mat)> Sections);

    sealed class MeshData
    {
        public readonly List<Lod> Lods = new();
        public float Height;               // metres, pivot to top
        public string? Error;
    }

    public static (List<(string name, ProcMesh.Section s, string material)> sections, HashSet<string> drawn, JsonObject report)
        Build(StageBuild.Ir ir, StageBuild.Placement pl, DefaultFileProvider provider, Func<Splines.V3, bool> inPhysicsBounds)
    {
        var report = new JsonObject();
        var doc = JsonNode.Parse(File.ReadAllText(Path.Combine(ir.Dir, "render", "stock_meshes.json")))!;
        long budget = doc["max_triangles"]?.GetValue<long>() ?? 8_000_000;
        var meshes = new Dictionary<string, MeshData>();
        var bySection = new Dictionary<string, ProcMesh.Section>();
        var drawn = new HashSet<string>();
        long tris = 0;
        int placed = 0, failed = 0, outside = 0, overBudget = 0;
        var perMesh = new SortedDictionary<string, int>();
        foreach (var inst in doc["instances"]!.AsArray())
        {
            string path = inst!["mesh"]!.GetValue<string>();
            if (!meshes.TryGetValue(path, out var md)) meshes[path] = md = Load(provider, path);
            if (md.Error is not null || md.Lods.Count == 0 || md.Height <= 0.01f) { failed++; continue; }
            var lod = md.Lods[Math.Clamp(inst["lod"]?.GetValue<int>() ?? 0, 0, md.Lods.Count - 1)];
            if (tris + lod.Idx.Length / 3 > budget) { overBudget++; continue; }
            var m = ObjectColliders.Trs(inst["transform"]);
            var origin = Vector3.Transform(Vector3.Zero, m);
            if (!inPhysicsBounds(pl.ToPhysics(origin.X, origin.Y, origin.Z))) { outside++; continue; }
            float k = (float)(inst["height_m"]!.GetValue<double>() / md.Height);
            // the game's local frame (X forward, Y right, Z up, cm) into the stage's (x, y up, z; m), turned so that the
            // whole chain to the visuals mesh is a rotation (not a mirror): the triangles keep their front faces
            Vector3 Local(Vector3 v, bool mirror) => new Vector3(v.X, v.Z, mirror ? -v.Y : v.Y) * (k / 100f);
            Vector3 Ue(Vector3 stage) { var u = pl.ToUe([stage.X, stage.Y, stage.Z]); return new Vector3((float)u.X, (float)u.Y, (float)u.Z); }
            var o = Ue(origin);
            Vector3 W(Vector3 local, bool mirror) => Ue(Vector3.Transform(Local(local, mirror), m)) - o;
            bool flip = Vector3.Dot(Vector3.Cross(W(Vector3.UnitX * 100, false), W(Vector3.UnitY * 100, false)), W(Vector3.UnitZ * 100, false)) < 0;
            foreach (var (first, n, mat) in lod.Sections)
            {
                if (!bySection.TryGetValue(mat, out var s)) bySection[mat] = s = new ProcMesh.Section();
                var map = new Dictionary<uint, int>();
                int Add(uint v)
                {
                    if (map.TryGetValue(v, out var known)) return known;
                    int at = s.Pos.Count;
                    s.Pos.Add(Ue(Vector3.Transform(Local(lod.Pos[v], flip), m)));
                    s.Nrm.Add(Vector3.Zero); s.Uv.Add(lod.Uv0[v]); s.Uv1.Add(lod.Uv1[v]);
                    return map[v] = at;
                }
                for (int t = first; t < first + n * 3; t += 3)
                {
                    int a = Add(lod.Idx[t]), b = Add(lod.Idx[t + 1]), c = Add(lod.Idx[t + 2]);
                    var up = -Vector3.Cross(s.Pos[b] - s.Pos[a], s.Pos[c] - s.Pos[a]);
                    s.Nrm[a] += up; s.Nrm[b] += up; s.Nrm[c] += up;
                    s.Idx.Add((uint)a); s.Idx.Add((uint)b); s.Idx.Add((uint)c);
                }
                tris += n;
            }
            foreach (var id in inst["ids"]!.AsArray()) drawn.Add(id!.GetValue<string>());
            placed++;
            perMesh[path] = perMesh.GetValueOrDefault(path) + 1;
        }
        var sections = new List<(string, ProcMesh.Section, string)>();
        foreach (var (mat, s) in bySection.OrderBy(kv => kv.Key))
        {
            if (s.Idx.Count == 0) continue;
            for (int i = 0; i < s.Nrm.Count; i++) s.Nrm[i] = s.Nrm[i] == Vector3.Zero ? Vector3.UnitZ : Vector3.Normalize(s.Nrm[i]);
            sections.Add(($"stock:{mat[(mat.LastIndexOf('/') + 1)..]}", s, mat));
        }
        report["placed"] = placed; report["triangles"] = tris; report["sections"] = sections.Count;
        report["not_loaded"] = failed; report["outside_physics_box"] = outside; report["over_budget"] = overBudget;
        report["per_mesh"] = new JsonObject(perMesh.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        report["mesh_errors"] = new JsonObject(meshes.Where(kv => kv.Value.Error is not null)
            .Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value.Error)));
        Console.WriteLine($"stock meshes: {placed} placed ({tris} triangles in {sections.Count} sections), {failed} not loaded, " +
                          $"{overBudget} over the budget, {outside} outside the physics box");
        return (sections, drawn, report);
    }

    /// The LODs of a /Game/... static mesh: vertices, UV0 and UV1, indices, and each section's material instance
    /// (sections whose material is not a MaterialInstanceConstant are left out).
    static MeshData Load(DefaultFileProvider provider, string gamePath)
    {
        var md = new MeshData();
        try
        {
            var pkg = provider.LoadPackage("acr/Content/" + gamePath["/Game/".Length..] + ".uasset");
            var mesh = pkg.GetExports().OfType<UStaticMesh>().First();
            var lods = mesh.RenderData!.LODs;
            float top = 0;
            for (int li = 0; li < lods.Length; li++)
            {
                var lod = lods[li];
                if (lod.PositionVertexBuffer is null || lod.VertexBuffer is null || lod.IndexBuffer is null || lod.Sections is null) continue;
                var verts = lod.PositionVertexBuffer.Verts;
                var vb = lod.VertexBuffer;
                int nuv = vb.NumTexCoords;
                var pos = new Vector3[verts.Length];
                var uv0 = new Vector2[verts.Length];
                var uv1 = new Vector2[verts.Length];
                for (int i = 0; i < verts.Length; i++)
                {
                    pos[i] = new Vector3(verts[i].X, verts[i].Y, verts[i].Z);
                    var a = vb.UV[i].UV[0];
                    uv0[i] = new Vector2(a.U, a.V);
                    var b = vb.UV[i].UV[nuv > 1 ? 1 : 0];
                    uv1[i] = new Vector2(b.U, b.V);
                    if (li == 0) top = Math.Max(top, verts[i].Z);
                }
                var idxBuf = lod.IndexBuffer;
                var idx = new uint[idxBuf.Length];
                for (int i = 0; i < idx.Length; i++) idx[i] = (uint)idxBuf[i];
                var secs = new List<(int, int, string)>();
                foreach (var sec in lod.Sections)
                {
                    string? mat = MaterialPath(mesh, sec.MaterialIndex);
                    if (mat is null) continue;
                    secs.Add((sec.FirstIndex, sec.NumTriangles, mat));
                }
                if (secs.Count > 0) md.Lods.Add(new Lod(pos, uv0, uv1, idx, secs));
            }
            md.Height = top / 100f;
            if (md.Lods.Count == 0) md.Error = "no LOD with a material instance";
        }
        catch (Exception ex)
        {
            md.Error = $"{ex.GetType().Name}: {ex.Message}";
        }
        return md;
    }

    /// "/Game/.../MI_X" of a mesh's material slot, or null if it is not a material instance (read loosely: the
    /// slot's MaterialInterface is a resolved import or export).
    static string? MaterialPath(UStaticMesh mesh, int slot)
    {
        try
        {
            dynamic sm = mesh.StaticMaterials![slot];
            object? mi = sm.MaterialInterface;
            if (mi is null) return null;
            dynamic d = mi;
            string cls = d.Class?.Name.ToString() ?? "";
            if (cls != "MaterialInstanceConstant") return null;
            string full = d.GetPathName();
            int dot = full.LastIndexOf('.');
            return dot > full.LastIndexOf('/') ? full[..dot] : full;
        }
        catch
        {
            return null;
        }
    }
}
