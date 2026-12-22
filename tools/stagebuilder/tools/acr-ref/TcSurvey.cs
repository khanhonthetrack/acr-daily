using System.Collections.Concurrent;
using System.Text.RegularExpressions;
using CUE4Parse.UE4.Assets.Exports.Material;
using CUE4Parse.UE4.Assets.Exports.StaticMesh;
using CUE4Parse.UE4.Assets.Exports.Texture;
using CUE4Parse.UE4.Objects.UObject;

namespace AcrRef;

/// Read-only surveys for the templates of a .tcacr stage's materials and meshes.
internal static class TcSurvey
{
    /// mic-survey --out <file>: every MaterialInstanceConstant: chain, own blend override, texture/static parameters.
    public static int Mics(Options o)
    {
        using var p = Program.Open(o);
        var re = new Regex(o.Filter ?? "/(MI|M)_", RegexOptions.IgnoreCase);
        var res = new ConcurrentBag<string>();
        Parallel.ForEach(p.Files.Keys.Where(k => k.EndsWith(".uasset") && re.IsMatch(k)), new ParallelOptions { MaxDegreeOfParallelism = 8 }, path =>
        {
            try
            {
                var mic = p.LoadPackage(path).GetExports().OfType<UMaterialInstanceConstant>().FirstOrDefault();
                if (mic is null) return;
                var chain = new List<string>(); UMaterialInterface? cur = mic; string? blend = null;
                while (cur is UMaterialInstance mi && chain.Count < 8)
                {
                    if (mi.GetOrDefault<CUE4Parse.UE4.Assets.Objects.FStructFallback>("BasePropertyOverrides") is { } bo && bo.GetOrDefault<bool>("bOverride_BlendMode"))
                        blend ??= bo.GetOrDefault<FName>("BlendMode").Text;
                    cur = mi.Parent?.Load<UMaterialInterface>(); chain.Add(cur?.Name ?? "?");
                }
                blend ??= (cur as UMaterial)?.GetOrDefault<FName>("BlendMode").Text ?? "?";
                var t = mic.TextureParameterValues.Select(v => { var tx = v.ParameterValue.Load<UTexture>(); bool vt = tx is UTexture2D t2 && t2.PlatformData?.VTData is not null; return $"{v.ParameterInfo.Name.Text}={tx?.Name}{(vt ? "[VT]" : "")}"; });
                var st = mic.StaticParameters?.StaticSwitchParameters?.Select(s => $"{s.Name}={(s.Value ? 1 : 0)}") ?? [];
                long size = p.Files[path].Size;
                res.Add($"{path}\t{string.Join(">", chain)}\t{blend}\t{size}\tT[{string.Join(",", t)}]\tS{mic.ScalarParameterValues.Length}\tV{mic.VectorParameterValues.Length}\tSW[{string.Join(",", st)}]");
            }
            catch (Exception e) { res.Add($"{path}\tERR {e.Message}"); }
        });
        File.WriteAllLines(o.Out!, res.Order());
        Console.WriteLine($"{res.Count} -> {o.Out}");
        return 0;
    }

    /// mesh-survey --filter <re> --out <file>: static meshes: LODs, vertices, Nanite, distance field, size.
    public static int Meshes(Options o)
    {
        using var p = Program.Open(o);
        var re = new Regex(o.Filter ?? "/SM_", RegexOptions.IgnoreCase);
        var res = new ConcurrentBag<string>();
        Parallel.ForEach(p.Files.Keys.Where(k => k.EndsWith(".uasset") && re.IsMatch(k)), new ParallelOptions { MaxDegreeOfParallelism = 8 }, path =>
        {
            try
            {
                var m = p.LoadPackage(path).GetExports().OfType<UStaticMesh>().FirstOrDefault();
                var rd = m?.RenderData; if (rd is null) return;
                res.Add($"{p.Files[path].Size,10}\t{path}\tlods {rd.LODs?.Length} verts {string.Join("/", rd.LODs?.Select(l => l.PositionVertexBuffer?.NumVertices.ToString() ?? "-") ?? [])} nanite {rd.NaniteResources?.PageStreamingStates?.Length} mats {m!.StaticMaterials?.Length}");
            }
            catch (Exception e) { res.Add($"         0\t{path}\tERR {e.Message}"); }
        });
        File.WriteAllLines(o.Out!, res.Order());
        Console.WriteLine($"{res.Count} -> {o.Out}");
        return 0;
    }
}
