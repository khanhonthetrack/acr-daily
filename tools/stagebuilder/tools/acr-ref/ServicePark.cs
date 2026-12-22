using System.Buffers.Binary;
using System.Text.Json.Nodes;

namespace AcrRef;

/// stagegen's render/service_park.json: the game's Rally Weekend service park, embedded in the host's persistent level
/// (WalesServicePark: its ServiceParkTargetPoint, where the car stands, and round it tents, trucks, vans, tools, lights,
/// decals, mechanics), moved as one to the stage's spot: every level actor whose root component (not attached to
/// another) stands within Reach of the target point is turned about it by the new heading less its own and carried
/// there, its yaw turned as much; its floor (the tarps) put on the stage's level ground. Left in Wales: the park's
/// ground mesh, the radio tower and the wind turbines on the hills, the grass and trees round it (PCG stamps rooted far
/// off), its refuel zone 400 m away.
internal static class ServicePark
{
    const double Reach = 8000;                                   // cm round the target point
    static readonly string[] Stay = ["SM_WalesServiceParkTerrain", "SM_MonSisRadioTower"];
    const string TargetClass = "ServiceParkTargetPoint", FloorMesh = "SM_ServiceParkTarpFloor";

    public static string SpecFile(StageBuild.Ir ir) => Path.Combine(ir.Dir, "render", "service_park.json");

    sealed record Root(int Actor, int Comp, double[] Loc, double[] Rot, string? Mesh, bool Attached);

    public static JsonObject Move(Options o, string outRoot, StageBuild.Ir ir, StageBuild.Placement pl)
    {
        var spec = JsonNode.Parse(File.ReadAllText(SpecFile(ir)))!;
        var pos = spec["pos"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
        double heading = spec["heading_deg"]!.GetValue<double>() * Math.PI / 180;
        var path = HostPaths.Resolve(outRoot, Scenery.Persistent);
        var pkg = new LegacyPackage(path);
        using var provider = Program.Open(o);
        var maps = provider.MappingsForGame!;
        var w = new UnvWalker(maps, cls => ActorClone.BlueprintSchema(pkg, cls, provider, maps))
        { StructName = i => i < 0 ? pkg.ImportName(-i - 1) : i > 0 ? pkg.ExportName(i - 1) : null };
        int level = Enumerable.Range(0, pkg.ExportCount).Single(e => pkg.ExportName(e) == "PersistentLevel" && pkg.ExportClass(e) == "Level");
        var r = new JsonObject();

        // every level actor's root component: where it stands (RelativeLocation, RelativeRotation), its mesh
        List<UnvWalker.Slot> Slots(int e, out int tail)
        {
            var d = pkg.GetExportData(e);
            int p = 0;
            w.Refs.Clear();
            var s = w.Block(d, ref p, w.Schema(pkg.ExportClass(e)));
            tail = p;
            return s;
        }
        double[] Doubles(byte[] d, UnvWalker.Slot? s) => s is null || s.Zero ? [0, 0, 0]
            : [BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(s.Start)), BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(s.Start + 8)),
               BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(s.Start + 16))];
        var roots = new List<Root>();
        int unread = 0;
        for (int a = 0; a < pkg.ExportCount; a++)
        {
            if (pkg.ExportOuter(a) - 1 != level || a == level) continue;
            try
            {
                var asl = Slots(a, out _);
                var rs = asl.FirstOrDefault(x => x.Name == "RootComponent" && !x.Zero);
                if (rs is null) continue;
                int c = BinaryPrimitives.ReadInt32LittleEndian(pkg.GetExportData(a).AsSpan(rs.Start)) - 1;
                if (c < 0) continue;
                var cd = pkg.GetExportData(c);
                var cs = Slots(c, out _);
                var loc = cs.FirstOrDefault(x => x.Name == "RelativeLocation");
                if (loc is null || loc.Zero) continue;                     // (at the origin: a manager, not a piece)
                var ms = cs.FirstOrDefault(x => x.Name == "StaticMesh" && !x.Zero);
                int mi = ms is null ? 0 : BinaryPrimitives.ReadInt32LittleEndian(cd.AsSpan(ms.Start));
                bool attached = cs.Any(x => x.Name == "AttachParent" && !x.Zero);
                roots.Add(new Root(a, c, Doubles(cd, loc), Doubles(cd, cs.FirstOrDefault(x => x.Name == "RelativeRotation")),
                                   mi < 0 ? pkg.ImportName(-mi - 1) : null, attached));
            }
            catch (Exception) { unread++; }
        }
        var target = roots.Single(x => pkg.ExportClass(x.Actor) == TargetClass);
        var tl = target.Loc;
        var near = roots.Where(x => Math.Sqrt((x.Loc[0] - tl[0]) * (x.Loc[0] - tl[0]) + (x.Loc[1] - tl[1]) * (x.Loc[1] - tl[1])) <= Reach).ToList();
        var floors = near.Where(x => x.Mesh == FloorMesh && !x.Attached).Select(x => x.Loc[2]).OrderBy(z => z).ToList();
        double hostFloor = floors.Count > 0 ? floors[floors.Count / 2] : tl[2] - 90;

        var ue = pl.ToUe(pos);
        double newYaw = GameProps.YawUe(pl, Math.Cos(heading), Math.Sin(heading));
        double turn = newYaw - target.Rot[1], tr = turn * Math.PI / 180, cos = Math.Cos(tr), sin = Math.Sin(tr);
        double dz = ue.Z - hostFloor;
        int moved = 0, attachedLeft = 0, stayed = 0;
        var perClass = new SortedDictionary<string, int>();
        foreach (var x in near)
        {
            if (x.Attached) { attachedLeft++; continue; }              // (moves with what it is attached to)
            if (x.Mesh is { } m && Stay.Contains(m)) { stayed++; continue; }
            double rx = x.Loc[0] - tl[0], ry = x.Loc[1] - tl[1];
            var loc = new byte[24];
            BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(0), ue.X + cos * rx - sin * ry);
            BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(8), ue.Y + sin * rx + cos * ry);
            BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(16), x.Loc[2] + dz);
            var rot = new byte[24];
            BinaryPrimitives.WriteDoubleLittleEndian(rot.AsSpan(0), x.Rot[0]);
            BinaryPrimitives.WriteDoubleLittleEndian(rot.AsSpan(8), Norm(x.Rot[1] + turn));
            BinaryPrimitives.WriteDoubleLittleEndian(rot.AsSpan(16), x.Rot[2]);
            var d = pkg.GetExportData(x.Comp);
            var cs = Slots(x.Comp, out int tail);
            pkg.SetExportData(x.Comp, ActorClone.With(d, cs, tail, w.Schema(pkg.ExportClass(x.Comp)),
                                                      new() { ["RelativeLocation"] = loc, ["RelativeRotation"] = rot }));
            moved++;
            var cls = pkg.ExportClass(x.Actor);
            perClass[cls] = perClass.GetValueOrDefault(cls) + 1;
        }
        pkg.SaveTo(path);
        r["moved"] = moved;
        r["attached_left_to_their_parents"] = attachedLeft;
        r["left_in_wales"] = stayed;
        r["unread_actors"] = unread;
        r["target"] = $"host ({tl[0] / 100:0.0}, {tl[1] / 100:0.0}, {tl[2] / 100:0.0}) m yaw {target.Rot[1]:0.0} -> " +
                      $"({ue.X / 100:0.0}, {ue.Y / 100:0.0}, {(tl[2] + dz) / 100:0.0}) m yaw {newYaw:0.0}; its floor {hostFloor / 100:0.00} -> {ue.Z / 100:0.00} m";
        r["per_class"] = new JsonObject(perClass.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        Console.WriteLine($"service park: {moved} actors moved to the stage ({r["target"]}), {stayed} left in Wales, {attachedLeft} attached");
        return r;
    }

    static double Norm(double deg) => ((deg % 360) + 540) % 360 - 180;
}
