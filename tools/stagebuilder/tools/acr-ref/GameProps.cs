using System.Buffers.Binary;
using System.Numerics;
using System.Text.Json.Nodes;
using CUE4Parse.FileProvider;
using V3 = AcrRef.Splines.V3;

namespace AcrRef;

/// The game's own props and people in the stage's cell (as Sando Rally's stages place the game's trees, rocks and signs),
/// referencing the player's game by path: nothing of a mesh, texture or animation is copied into the stage.
///   - Place: the host level's own start line, flying finish and stop control (Hafren South forward: its gantries, the
///     START / flying-finish / STOP boards, the start timer, the marshals and the timekeeper at his table) copied as
///     actors out of the host's cells (ActorClone) onto the stage, each at the same distance from its timing line along
///     the road; across the road, a gantry is centred and sized to the road, boards stand on the barrier line (stagegen
///     leaves it open there), marshals behind it; heights from the stage's own ground. Plus the game's marshals at the
///     spots render/game_props.json lists ({"marshal": true, "pos": [x, y, z] stage.json frame m, "yaw": heading deg,
///     atan2(dz, dx)}), a few of the host's marshals in turn.
///   - Add: render/game_props.json's {"mesh": "/Game/...", "pos", "yaw", "scale"} entries as StaticMeshComponents of an
///     actor already there (no attach parent: their transform is the world's). Component data: an unversioned block
///     {StaticMesh, RelativeLocation, RelativeRotation, RelativeScale3D} (StaticMeshComponent indices 4, 163, 164, 165)
///     and the 20-byte native tail every StaticMeshComponent of the host level has; preload dependencies as the host
///     level's (the mesh, the class and its default object, the owner).
internal static class GameProps
{
    internal sealed record Prop(string Mesh, Vector3 PosUe, double YawDeg, double Scale, string Why);
    /// A host actor to copy: its cell, its name, the timing line it belongs to (start, finish, stop) and how it is placed
    /// across the road: gantry (centred, sized to the road), board (on the barrier line), edge (beside the boards), marshal
    /// (behind the barriers), table (further back: the timekeeper's table and chair).
    /// Mesh: a plain StaticMeshActor's mesh, placed as a copy of PropActor carrying it (a copied plain one is not drawn).
    internal sealed record Piece(string Cell, string Actor, string Anchor, string Kind, string? Mesh = null);

    /// stage-build --game-props 1
    internal static bool Enabled;

    const string A0I1 = "A0I1JHQ2458PSST2XD0UTWQ2I", V1E5 = "1VE5TA0IWCY2WXDOZJ6QI078L", A997 = "997AJRQC06C90SQNWJ25QUUCR",
                 V9AK = "9VAKZZ4J0CHZBS2WNRILCQXWO", Q0QY7 = "0QY7AIYF1F7BYQ1BH0V2NX22R", M85MJ = "85MJ1ZUS1FD60A7R9B6EUYA4U";

    /// Hafren South forward's own: start line (RaceSector0), flying finish (RaceSector3), stop control (EndSequenceTrigger).
    static readonly Piece[] Host =
    [
        new(A0I1, "BC_GantryWales_C_UAID_F02F74CC4837665002_2052381928", "start", "gantry"),
        new(V1E5, "StaticMeshActor_UAID_04421A0DCF0D088202_1217937184", "start", "board"),            // START
        new(V1E5, "StaticMeshActor_UAID_04421A0DCF0D088202_1254287185", "start", "board"),            // START
        // the timer: 5 m after the line, behind the barriers (1.3 m tall); a plain StaticMeshActor, so its mesh on PropActor
        new(V1E5, "StaticMeshActor_UAID_04421A0DCF0D5E8202_1896854945", "start", "behind", "/Game/Props/RallyProps/RaceTimer/SM_RaceTimer"),
        new(V1E5, "StaticMeshActor_UAID_04421A0DCF0D088202_1387011188", "start", "board"),            // end of the control zone
        new(A0I1, "BC_StopMarshalStartSequence_C_UAID_04421A0DCF0D5E8202_1628053717", "start", "edge"), // the starter, his stick
        new(A0I1, "BC_Marshal_C_UAID_04421A0DCF0D5E8202_1764787942", "start", "marshal"),
        new(A0I1, "BC_Marshal_C_UAID_04421A0DCF0D5E8202_1771437943", "start", "marshal"),
        new(A0I1, "BC_Marshal_C_UAID_04421A0DCF0D5E8202_1777612944", "start", "marshal"),
        new(A997, "BC_GantryWales_C_UAID_F02F74CC4837675002_1114188106", "finish", "gantry"),
        new(V9AK, "StaticMeshActor_UAID_04421A0DCF0D088202_1584164189", "finish", "board"),           // flying finish
        new(V9AK, "StaticMeshActor_UAID_04421A0DCF0D088202_1605025190", "finish", "board"),
        new(V9AK, "StaticMeshActor_UAID_04421A0DCF0D098202_1142713380", "finish", "board"),           // 100 m before it
        new(V9AK, "StaticMeshActor_UAID_04421A0DCF0D098202_1147371381", "finish", "board"),
        new(Q0QY7, "BC_GantryWales_C_UAID_F02F74CC4837675002_1166079107", "stop", "gantry"),
        new(M85MJ, "StaticMeshActor_UAID_04421A0DCF0D088202_1670054191", "stop", "board"),            // STOP
        new(M85MJ, "StaticMeshActor_UAID_04421A0DCF0D088202_1685251192", "stop", "board"),
        // waves the cars in, in the middle of the road just past the stop line (as in the host)
        new(Q0QY7, "BC_StopMarshalEndSequence_C_UAID_04421A0DCF0D5D8202_1917927253", "stop", "middle"),
        new(Q0QY7, "BC_MarshalStartEndSequencePC_C_UAID_04421A0DCF0D5D8202_1827871251", "stop", "table"), // the timekeeper
        new(Q0QY7, "BC_Marshal_C_UAID_04421A0DCF0D5C8202_1719491067", "stop", "marshal"),             // camera
        new(Q0QY7, "BC_Marshal_C_UAID_04421A0DCF0D5D8202_1841540252", "stop", "marshal"),             // notepad
        new(Q0QY7, "BC_Marshal_C_UAID_04421A0DCF0D5D8202_1985725512", "stop", "marshal"),             // video camera
        new(Q0QY7, "BC_Marshal_C_UAID_04421A0DCF0D5D8202_2011079513", "stop", "marshal"),
        new(Q0QY7, "BC_Marshal_C_UAID_04421A0DCF0D5D8202_2049383514", "stop", "marshal"),
    ];

    /// The host's marshals along the route, in turn for render/game_props.json's marshal spots (standing, with a radio,
    /// a camera; men and women).
    static readonly (string cell, string actor)[] RouteMarshals =
    [
        ("16VYS65KD3DZ333RTYGB0X60L", "BC_Marshal_C_UAID_04421A0DCF0D108202_1739573655"),
        ("2FFZMJOCWBEPIZ4YGP503YFX7", "BC_Marshal_C_UAID_04421A0DCF0D0F8202_1637152446"),
        ("16VYS65KD3DZ333RTYGB0X60L", "BC_Marshal_C_UAID_04421A0DCF0D108202_1739581656"),
        ("6QHQCR14H1B6Z482PRN3KQ86H", "BC_Marshal_C_UAID_04421A0DCF0D0F8202_1364303441"),
        ("5OWDW4K89KK8XU0UCXUHKR78W", "BC_Marshal_C_UAID_04421A0DCF0D0F8202_2052159459"),
        ("5PR02V8YTRH0M9RX3WBZ88RLQ", "BC_Marshal_C_UAID_04421A0DCF0D4D8202_1243084331"),
        ("C3QS21PSH8A7XG8BQEKKHI66O", "BC_Marshal_C_UAID_04421A0DCF0D0F8202_1123852435"),
        ("7O80TL828EEN9GFVUZH00HQYQ", "BC_Marshal_C_UAID_04421A0DCF0D0F8202_1797604452"),
        ("3QGF4ZWWA88EGPQ71ZPXHEPTY", "BC_Marshal_C_UAID_04421A0DCF0D0E8202_1458067243"),
        ("3QNL7M8YURUHOOLI89WK0Y6SR", "BC_Marshal_C_UAID_04421A0DCF0D0E8202_1385317241"),
    ];

    /// The game's gantries by leg spacing: half the distance between the legs' centres (cm).
    static readonly (string mesh, double half)[] Gantries =
    [
        ("/Game/Props/RallyProps/Gantries/SM_RallyGantry6m", 350), ("/Game/Props/RallyProps/Gantries/SM_RallyGantry7m", 400),
        ("/Game/Props/RallyProps/Gantries/SM_RallyGantry8m", 450), ("/Game/Props/RallyProps/Gantries/SM_RallyGantry9m", 500),
    ];

    // across the road, beyond the road edge (cm): the barrier line (stagegen/event.py CITY fence_from_edge_m), a gantry
    // leg's centre, and the least room behind the barriers for a marshal and for the timekeeper's table
    const double BarrierLine = 45, Edge = 60, LegOut = 130, Behind = 130, TableBehind = 190;
    // a skeletal marshal faces its mesh's +Y: its yaw is the facing heading less 90 degrees
    const double MarshalYawOffset = -90;
    const int MaxRouteMarshals = 60;
    const float MaxGantryScale = 1.5f;

    /// Half road widths along a centre line from border points (cm): nearest two border points on that side.
    internal sealed class HalfWidths : IHalfWidth
    {
        readonly (double s, double w)[][] _side = new (double, double)[2][];
        public HalfWidths(StageBuild.Polyline line, IEnumerable<V3> border)
        {
            var l = new List<(double, double)>[] { new(), new() };
            foreach (var p in border)
            {
                var (s, lat, _, _) = line.Project(p);
                l[lat >= 0 ? 1 : 0].Add((s, Math.Abs(lat)));
            }
            for (int k = 0; k < 2; k++) _side[k] = l[k].OrderBy(x => x.Item1).ToArray();
        }
        public double At(double s, int side)
        {
            var a = _side[side > 0 ? 1 : 0];
            if (a.Length == 0) return 300;
            int i = Array.BinarySearch(a.Select(x => x.s).ToArray(), s);
            if (i < 0) i = ~i;
            var near = new[] { i - 1, i }.Where(j => j >= 0 && j < a.Length).Select(j => a[j].w).ToArray();
            return near.Average();
        }
    }

    /// The stage's own carriageway, half its width (cm) at s on a side: out from the centre line in 10 cm steps until the
    /// ground's surface is none of those found along the centre line (the road, its start zone, its bays). (The stage's
    /// gates are its track border, wider than a city street.)
    internal sealed class RoadEdges : IHalfWidth
    {
        readonly SurfaceGrid _g;
        readonly StageBuild.Polyline _line;
        readonly HashSet<string> _road = new();
        readonly Dictionary<(int, int), double> _cache = new();
        public RoadEdges(SurfaceGrid g, StageBuild.Polyline line)
        {
            _g = g; _line = line;
            for (double s = 0; s < line.Length; s += 200)
            {
                var p = line.At(s, 0, 0, out _);
                if (g.At(p.X / 100, p.Y / 100) is { } c) _road.Add(c);
            }
        }
        public double At(double s, int side)
        {
            var key = ((int)Math.Round(s / 100), side);
            if (_cache.TryGetValue(key, out var v)) return v;
            for (double d = 0; d <= 2000; d += 10)
            {
                var p = _line.At(s, side * d, 0, out _);
                var c = _g.At(p.X / 100, p.Y / 100);
                if (c is null || !_road.Contains(c)) return _cache[key] = Math.Max(100, d - 5);
            }
            return _cache[key] = 2000;
        }
    }

    internal interface IHalfWidth { double At(double s, int side); }

    /// road-edges --ir <stage dir>: the carriageway's half widths (RoadEdges) at the timing gates and every 250 m.
    public static int RoadEdgesCli(Options o)
    {
        var ir = StageBuild.Ir.Load(o.Named["ir"]);
        var pl = StageBuild.Solve(ir, 0);
        var line = new StageBuild.Polyline(ir.Centre.Select(pl.ToUe).ToList());
        var re = new RoadEdges(new SurfaceGrid(Path.Combine(ir.Dir, "collision.glb"), pl), line);
        var at = ir.Timing.Select(t => (t.type, s: t.distance * 100.0)).Concat(Enumerable.Range(0, (int)(line.Length / 25000) + 1).Select(i => ("", i * 25000.0)));
        foreach (var (type, s) in at.OrderBy(x => x.Item2))
            Console.WriteLine($"{s / 100,8:0} m {type,-7} left {re.At(s, -1) / 100:0.0} m, right {re.At(s, 1) / 100:0.0} m");
        return 0;
    }

    /// Copies the host's start, flying finish and stop control, and the game's marshals at stagegen's marshal spots.
    public static JsonObject Place(LegacyPackage cell, StageBuild.Ir ir, StageBuild.Placement pl, DefaultFileProvider provider, string cellsDir,
                                   StageBuild.Polyline hostLine, StageBuild.Polyline newLine, HalfWidths hostHw, IHalfWidth? newHw,
                                   Dictionary<string, (double host, double stage)> anchors, Dr2Materials? mats = null)
    {
        var r = new JsonObject();
        Dictionary<string, string>? replace = null;
        if (mats is not null)
        {
            try
            {
                if (Livery(ir, provider, mats, r) is { } livery) replace = new() { [GantryMaterial] = livery };
            }
            catch (Exception e) { r["livery"] = $"not painted ({e.Message}): the gantries keep the game's"; Console.WriteLine($"gantry livery: {e.Message}"); }
        }
        var src = new ActorClone.Sources(cellsDir, provider);
        var ground = Ground(ir, pl);
        double Z(double x, double y, double fallback) => ground.At(new Vector2((float)x, (float)y)) ?? fallback;
        newHw ??= new RoadEdges(new SurfaceGrid(Path.Combine(ir.Dir, "collision.glb"), pl), newLine);
        var specs = new List<ActorClone.Spec>();
        var placed = new JsonArray();
        foreach (var p in Host)
        {
            var (loc, rot, cls) = src.Root(p.Cell, p.Actor);
            var (hs, lat, _, hHead) = hostLine.Project(new V3(loc.X, loc.Y, loc.Z));
            var (ah, an) = anchors[p.Anchor];
            double s = an + (hs - ah);
            int side = lat >= 0 ? 1 : -1;
            double out0 = Math.Abs(lat) - hostHw.At(hs, side);                  // beyond the host's road edge (cm)
            double hwN = newHw.At(s, side);
            double latN = p.Kind switch
            {
                "gantry" => 0,
                "middle" => lat,
                "board" => side * (hwN + BarrierLine),
                "edge" => side * (hwN + Edge),
                "table" => side * (hwN + Math.Max(out0, TableBehind)),
                _ => side * (hwN + Math.Max(out0, Behind)),
            };
            var at = newLine.At(s, latN, 0, out double nHead);
            double yaw = Norm(rot.Y + (nHead - hHead) * 180 / Math.PI);
            Vector3? scale = null;
            string? mesh = null;
            if (p.Kind == "gantry")
            {
                // legs outside the barrier lines on both sides: the smallest gantry whose legs reach, a little larger if none;
                // over a wide road no taller than MaxGantryScale, its arch stretched across instead
                double half = Math.Max(newHw.At(s, 1), newHw.At(s, -1)) + LegOut;
                var g = Gantries.FirstOrDefault(x => x.half >= half / 1.12);
                if (g.mesh is null) g = Gantries[^1];
                mesh = g.mesh;
                float across = (float)Math.Max(1, half / g.half), up = Math.Min(across, MaxGantryScale);
                scale = new Vector3(across, up, up);
            }
            var pos = new Vector3((float)at.X, (float)at.Y, (float)(p.Kind == "gantry" ? at.Z : Z(at.X, at.Y, at.Z)));
            specs.Add(p.Mesh is { } plain
                ? new ActorClone.Spec(V1E5, PropActor, pos, yaw, $"{p.Anchor} {p.Kind}", RootMesh: plain, NoPhysics: true)
                : new ActorClone.Spec(p.Cell, p.Actor, pos, yaw, $"{p.Anchor} {p.Kind}", RootMesh: mesh, Scale3: scale,
                                      Edit: cls == Starter ? StarterTriggers(newLine, pos, yaw, s, r) : null));
            placed.Add($"{p.Anchor} {p.Kind} {cls}: host s {(hs - ah) / 100:+0.0;-0.0} m, {lat / 100:0.0} m across ({out0 / 100:0.0} m beyond the edge; " +
                       $"road half width here {hwN / 100:0.0} m) -> {latN / 100:0.0} m across, yaw {rot.Y:0} -> {yaw:0}" +
                       $"{(mesh is null ? "" : $", {mesh[(mesh.LastIndexOf('/') + 1)..]} x{scale!.Value.X:0.00} across, x{scale.Value.Z:0.00} up")}");
        }
        // ACRXS_PROPS_TEST=1: a row of test props just after the start line, in sight of the car at the start (which way
        // of placing a single game mesh is drawn)
        if (Environment.GetEnvironmentVariable("ACRXS_PROPS_TEST") == "1")
        {
            var (_, sa) = anchors["start"];
            var tests = new (string why, string mesh, double s, double lat, bool plain, bool noPhys)[]
            {
                ("test maple prop no physics", "/Game/Foliage/Trees/Blackmaple/SM_Blackmaple01", 1200, -250, false, true),
                ("test bale prop no physics", "/Game/Props/RallyProps/ChicaneBaleA/SM_ChicaneBaleA", 1200, 250, false, true),
                ("test bale prop physics", "/Game/Props/RallyProps/ChicaneBaleA/SM_ChicaneBaleA", 1800, 250, false, false),
                ("test bale plain movable", "/Game/Props/RallyProps/ChicaneBaleA/SM_ChicaneBaleA", 1800, -250, true, false),
                ("test maple prop scale 1", "/Game/Foliage/Trees/Blackmaple/SM_Blackmaple02", 2400, 0, false, false),
            };
            foreach (var t in tests)
            {
                var at = newLine.At(sa + t.s, t.lat, 0, out double h);
                var pos = new Vector3((float)at.X, (float)at.Y, (float)at.Z);
                specs.Add(t.plain
                    ? new ActorClone.Spec(V1E5, "StaticMeshActor_UAID_04421A0DCF0D5E8202_1896854945", pos, h * 180 / Math.PI, t.why, RootMesh: t.mesh, Movable: true)
                    : new ActorClone.Spec(V1E5, PropActor, pos, h * 180 / Math.PI, t.why, RootMesh: t.mesh, NoPhysics: t.noPhys));
            }
        }
        // ACRXS_PENALTY_TEST=1: a physics prop tagged as the game's cones (the engine's cube, a box collider), a metre
        // across, in the middle of the road 15 m after the start line, in the car's way from the start (2026-11-12: the
        // car passed through it, no penalty: the game's props-collision penalty is 0 s in all its modes)
        if (Environment.GetEnvironmentVariable("ACRXS_PENALTY_TEST") == "1")
        {
            var (_, sa) = anchors["start"];
            var at = newLine.At(sa + 1500, 0, 0, out double h);
            var pos = new Vector3((float)at.X, (float)at.Y, (float)(Z(at.X, at.Y, at.Z) + 75));
            specs.Add(new ActorClone.Spec(V1E5, PropActor, pos, h * 180 / Math.PI, "test spectator body", RootMesh: "/Engine/BasicShapes/Cube",
                                          Scale3: new Vector3(1, 1, 1.5f), Edit: StockTags(cell, [PenaltyTag])));
            r["penalty_test"] = "a tagged physics cube 15 m after the start line, in the middle of the road";
        }
        // stagegen's marshal spots: the host's marshals in turn, at most MaxRouteMarshals of them, evenly spread (each an
        // animated character with its own skeleton, all in the stage's one always-loaded cell)
        int k = 0;
        var file = Path.Combine(ir.Dir, "render", "game_props.json");
        var spots = File.Exists(file)
            ? JsonNode.Parse(File.ReadAllText(file))!.AsArray().Where(e => e?["marshal"]?.GetValue<bool>() == true).ToList()
            : [];
        if (spots.Count > MaxRouteMarshals)
            spots = Enumerable.Range(0, MaxRouteMarshals).Select(i => spots[(int)((i + 0.5) * spots.Count / MaxRouteMarshals)]).ToList();
        r["route_marshal_spots"] = $"{spots.Count} placed";
        foreach (var e in spots)
            {
                var pos = e!["pos"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
                var ue = pl.ToUe(pos);
                double h = (e["yaw"]?.GetValue<double>() ?? 0) * Math.PI / 180;
                var (c, a) = RouteMarshals[k++ % RouteMarshals.Length];
                specs.Add(new ActorClone.Spec(c, a, new Vector3((float)ue.X, (float)ue.Y, (float)Z(ue.X, ue.Y, ue.Z)),
                                              Norm(YawUe(pl, Math.Cos(h), Math.Sin(h)) + MarshalYawOffset), "route marshal"));
            }
        // stagegen's spectator spots: the game's crowds
        var people = File.Exists(file)
            ? JsonNode.Parse(File.ReadAllText(file))!.AsArray().Where(e => e?["spectator"]?.GetValue<bool>() == true).Select(e =>
            {
                var pos = e!["pos"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
                var ue = pl.ToUe(pos);
                double h = (e["yaw"]?.GetValue<double>() ?? 0) * Math.PI / 180;
                return (new Vector3((float)ue.X, (float)ue.Y, (float)ue.Z), Norm(YawUe(pl, Math.Cos(h), Math.Sin(h)) + MarshalYawOffset));
            }).ToList()
            : [];
        try { specs.AddRange(Crowds(cell, src, cellsDir, people, r)); }
        catch (Exception e) { r["crowds"] = $"not placed ({e.Message})"; Console.WriteLine($"game crowds: {e.Message}"); }
        // stagegen's trees and bales by path (TakeStock): the game's meshes, each a copy of one of the host's plain
        // StaticMeshActors (the start timer's) with its mesh swapped. (Copies of the host's instanced-mesh containers
        // refilled with them - Instanced - load but draw nothing in game: its Blueprint keeps its own counsel.)
        var covers = new Dictionary<string, string>();
        if (mats is not null)
        {
            try { covers = CoverMaterials(ir, provider, mats, r); }
            catch (Exception e) { r["barrier_covers"] = $"not painted ({e.Message}): the barriers keep the game's covers"; Console.WriteLine($"barrier covers: {e.Message}"); }
        }
        string? nightLamp = null;
        if (mats is not null && _stock.Any(x => x.Lantern))
        {
            try { nightLamp = mats.NightLampMic(); }
            catch (Exception e) { r["lanterns"] = $"no night lamp material ({e.Message}): the lanterns' glass the plain cube"; Console.WriteLine($"lanterns: {e.Message}"); }
        }
        specs.AddRange(StockActors(cell, r, covers, nightLamp));
        r["host_pieces"] = placed;
        r["route_marshals"] = k;
        r["copies"] = ActorClone.Run(cell, specs, src, replace);
        Console.WriteLine($"game props: the host's start, flying finish and stop ({Host.Length} actors), {k} marshals along the route");
        return r;
    }

    static double Norm(double deg) => ((deg % 360) + 540) % 360 - 180;

    // ---- the game's trees and bales, instanced ---------------------------------------------------------------------------

    /// stagegen's render/stock_meshes.json with "by_path": its trees (and the rally's bales) as the game's meshes by
    /// path: taken here (Visuals, before it draws the objects: the ids it then leaves out), placed by Place.
    /// Physics: a physics prop as the game's own (knocked about when hit; else its physics off); Tags: the actor's tags
    /// (Penalty.CurveCut.Cone: the game's props-collision penalty when hit, as its corner-cutting cones).
    /// Materials: the mesh's slots' materials (a package, "cover:<name>": a barrier cover of the stage's, CoverMaterials;
    /// null: the mesh's own). (A car meets only the stage's own colliders, its BakedData: a copied prop, physics or
    /// not, with a simple collider or not, stops no car; a tagged one, physics and a box collider as the game's cones,
    /// gave no penalty either, and the game's props-collision penalty is 0 s in all its modes, 2026-11-12.)
    /// Lantern: a lamp's glass, lit at night only (LanternActor).
    internal sealed record StockInstance(string Mesh, Vector3 Origin, Vector3 X, Vector3 Y, Vector3 Z, bool Physics = false, string[]? Tags = null,
                                         string?[]? Materials = null, bool Lantern = false);
    static readonly List<StockInstance> _stock = new();

    /// Whether render/stock_meshes.json asks for the game's meshes by path.
    public static bool StockByPath(StageBuild.Ir ir)
    {
        var f = Path.Combine(ir.Dir, "render", "stock_meshes.json");
        return File.Exists(f) && JsonNode.Parse(File.ReadAllText(f))?["by_path"]?.GetValue<bool>() == true;
    }

    /// The by-path instances: each one's UE frame (its mesh's local axes in UE cm per mesh cm, scaled to its height_m,
    /// turned as StockMeshes turns its copies: never a mirror); the ids of what they stand for (left out of the drawn objects).
    public static HashSet<string> TakeStock(StageBuild.Ir ir, StageBuild.Placement pl, DefaultFileProvider provider,
                                            Func<V3, bool> inPhysicsBounds, JsonObject report)
    {
        _stock.Clear();
        var drawn = new HashSet<string>();
        var doc = JsonNode.Parse(File.ReadAllText(Path.Combine(ir.Dir, "render", "stock_meshes.json")))!;
        var tops = new Dictionary<string, float>();
        int notLoaded = 0, outside = 0;
        var perMesh = new SortedDictionary<string, int>();
        foreach (var inst in doc["instances"]!.AsArray())
        {
            string path = inst!["mesh"]!.GetValue<string>();
            if (!tops.TryGetValue(path, out float top)) tops[path] = top = MeshTop(provider, path);
            if (top <= 0.01f) { notLoaded++; continue; }
            var m = ObjectColliders.Trs(inst["transform"]);
            var origin = Vector3.Transform(Vector3.Zero, m);
            if (!inPhysicsBounds(pl.ToPhysics(origin.X, origin.Y, origin.Z))) { outside++; continue; }
            float k = (float)(inst["height_m"]!.GetValue<double>() / top);
            Vector3 Local(Vector3 v, bool mirror) => new Vector3(v.X, v.Z, mirror ? -v.Y : v.Y) * (k / 100f);
            Vector3 Ue(Vector3 stage) { var u = pl.ToUe([stage.X, stage.Y, stage.Z]); return new Vector3((float)u.X, (float)u.Y, (float)u.Z); }
            var o = Ue(origin);
            Vector3 W(Vector3 local, bool mirror) => Ue(Vector3.Transform(Local(local, mirror), m)) - o;
            bool flip = Vector3.Dot(Vector3.Cross(W(Vector3.UnitX * 100, false), W(Vector3.UnitY * 100, false)), W(Vector3.UnitZ * 100, false)) < 0;
            _stock.Add(new StockInstance(path, o, W(Vector3.UnitX * 100, flip) / 100, W(Vector3.UnitY * 100, flip) / 100, W(Vector3.UnitZ * 100, flip) / 100,
                inst["physics"]?.GetValue<bool>() == true, inst["tags"]?.AsArray().Select(t => t!.GetValue<string>()).ToArray(),
                inst["materials"]?.AsArray().Select(t => t?.GetValue<string>()).ToArray(), inst["lantern"]?.GetValue<bool>() == true));
            foreach (var id in inst["ids"]!.AsArray()) drawn.Add(id!.GetValue<string>());
            perMesh[path] = perMesh.GetValueOrDefault(path) + 1;
        }
        report["placed"] = _stock.Count; report["not_loaded"] = notLoaded; report["outside_physics_box"] = outside;
        report["per_mesh"] = new JsonObject(perMesh.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        Console.WriteLine($"stock meshes by path: {_stock.Count} instances of {perMesh.Count} meshes, {notLoaded} not loaded, {outside} outside the physics box");
        return drawn;
    }

    /// instanced-copy --cell <legacy cell .umap> --from <the host's legacy cells> --out <dir> --at <x,y,z UE cm>: four
    /// maples and two chicane bales in a copy of the host's instanced-mesh container (a try of Place's instancing).
    public static int InstancedCli(Options o)
    {
        using var provider = Program.Open(o);
        var cellPath = o.Named["cell"];
        var cell = new LegacyPackage(cellPath);
        var src = new ActorClone.Sources(o.Named["from"], provider);
        var a = o.Named["at"].Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
        var at = new Vector3(a[0], a[1], a[2]);
        _stock.Clear();
        for (int i = 0; i < 4; i++)
            _stock.Add(new StockInstance("/Game/Foliage/Trees/Blackmaple/SM_Blackmaple0" + (i + 1), at + new Vector3(600 * i, 800, 0), Vector3.UnitX, Vector3.UnitY, Vector3.UnitZ));
        for (int i = 0; i < 2; i++)
            _stock.Add(new StockInstance("/Game/Props/RallyProps/ChicaneBaleA/SM_ChicaneBaleA", at + new Vector3(170 * i, -500, 0), Vector3.UnitX, Vector3.UnitY, Vector3.UnitZ));
        var r = new JsonObject();
        r["copies"] = ActorClone.Run(cell, Instanced(cell, r), src);
        cell.SaveTo(Path.Combine(o.Out!, Path.GetFileName(cellPath)));
        Console.WriteLine(r.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// export-some <package> --match <regex> --out <json> [--limit n]: the exports whose name or outer's name matches, as
    /// JSON, without reading the others (a stage cell's visuals mesh is too large to export whole).
    public static int ExportSomeCli(Options o)
    {
        using var provider = Program.Open(o);
        var pkg = (CUE4Parse.UE4.Assets.IoPackage)provider.LoadPackage(o.Positional[0]);
        var re = new System.Text.RegularExpressions.Regex(o.Named["match"]);
        var names = pkg.ExportMap.Select(x => pkg.CreateFNameFromMappedName(x.ObjectName).Text).ToArray();
        var picked = new List<object>();
        for (int i = 0; i < names.Length && picked.Count < (o.Limit ?? 40); i++)
        {
            ulong outer = pkg.ExportMap[i].OuterIndex.Value;   // FPackageObjectIndex: an export's index when it is one
            string outerName = outer < (ulong)names.Length ? names[(int)outer] : "";
            if (!re.IsMatch(names[i]) && !re.IsMatch(outerName)) continue;
            picked.Add(pkg.ExportsLazy[i].Value);
        }
        File.WriteAllText(o.Out!, Newtonsoft.Json.JsonConvert.SerializeObject(picked, Newtonsoft.Json.Formatting.Indented));
        Console.WriteLine($"{picked.Count} exports -> {o.Out}");
        return 0;
    }

    /// A /Game/... (or /Engine/...) static mesh's top (m above its pivot, LOD 0's vertices), or 0 if it does not load.
    static float MeshTop(DefaultFileProvider provider, string gamePath)
    {
        try
        {
            string file = gamePath.StartsWith("/Engine/") ? "Engine/Content/" + gamePath["/Engine/".Length..] : "acr/Content/" + gamePath["/Game/".Length..];
            var mesh = provider.LoadPackage(file + ".uasset").GetExports()
                .OfType<CUE4Parse.UE4.Assets.Exports.StaticMesh.UStaticMesh>().First();
            return mesh.RenderData!.LODs[0].PositionVertexBuffer!.Verts.Max(v => v.Z) / 100f;
        }
        catch { return 0; }
    }

    /// The host's START board: a BC_PhysicsActor (the game's knockable props: a StaticMeshActor Blueprint, its mesh
    /// Movable). A copy of a plain StaticMeshActor loads into the stage's cell but is never drawn (Static or Movable);
    /// a copy of this one is. Used for any single mesh, its physics off (NoPhysics).
    internal const string PropCell = V1E5, PropActor = "StaticMeshActor_UAID_04421A0DCF0D088202_1217937184";

    /// The game's props-collision penalty (BC_RacePenaltyPolicyPropsCollision: 5 s light, 10 s realistic) is for a car
    /// that hits an actor with this tag, as its corner-cutting cones carry.
    const string PenaltyTag = "Penalty.CurveCut.Cone";

    /// A copy of PropActor with these actor tags (AActor.Tags: TArray<FName>).
    static ActorClone.Edit StockTags(LegacyPackage cell, string[] tags) => (cls, name, d, slots, tail, schema) =>
    {
        if (name != PropActor) return d;                         // the actor
        using var ms = new MemoryStream();
        var w = new BinaryWriter(ms);
        w.Write(tags.Length);
        foreach (var t in tags) { w.Write(cell.AddExportName(t)); w.Write(0); }
        w.Flush();
        return ActorClone.With(d, slots, tail, schema, new() { ["Tags"] = ms.ToArray() });
    };

    /// The host's starter (BC_StopMarshalStartSequence: his animations authored for a starter 3 m left of the road)
    /// waits at the roadside and walks into the road when a car passes his Start trigger (a child actor, 78 m before
    /// him in the host, whose cars start 127 m before the line); at his ComeCloser trigger (26 m before him) he waves it
    /// on to the line. A stage's car starts nearer (StageBuild.MinRouteS: London's 35 m before the line), past his Start
    /// trigger: that never fires and at ComeCloser he is in the road at once (the user saw him appear there). His Start
    /// trigger is brought to StarterStartAhead ahead of the car's start (along his own line to it, the host's).
    const string Starter = "BC_StopMarshalStartSequence_C";
    const double StarterStartAhead = 200;

    static ActorClone.Edit StarterTriggers(StageBuild.Polyline line, Vector3 at, double yawDeg, double s, JsonObject r) => (cls, name, d, slots, tail, schema) =>
    {
        if (cls != "ChildActorComponent" || name != "Start") return d;
        var sl = slots.FirstOrDefault(x => x.Name == "RelativeLocation" && !x.Zero);
        if (sl is null) { r["starter_start_trigger"] = "no RelativeLocation: left"; return d; }
        double vx = BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start)), vy = BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start + 8)),
               vz = BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start + 16));
        double c = Math.Cos(yawDeg * Math.PI / 180), sn = Math.Sin(yawDeg * Math.PI / 180);
        double S(double f) => line.Project(new V3(at.X + f * (vx * c - vy * sn), at.Y + f * (vx * sn + vy * c), at.Z + f * vz)).s;
        double before = Math.Sqrt(vx * vx + vy * vy), want = StageBuild.MinRouteS + StarterStartAhead;
        if (s - before >= want) { r["starter_start_trigger"] = $"{before / 100:0.0} m before him (s {S(1) / 100:0.0} m): left as it is"; return d; }
        double f = Math.Max(0.1, (s - want) / before);
        var loc = new byte[24];
        BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(0), vx * f);
        BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(8), vy * f);
        BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(16), vz * f);
        r["starter_start_trigger"] = $"{before / 100:0.0} m before him -> {before * f / 100:0.0} m (s {S(f) / 100:0.0} m; the car starts at s {StageBuild.MinRouteS / 100:0} m)";
        return ActorClone.With(d, slots, tail, schema, new() { ["RelativeLocation"] = loc });
    };

    /// A lantern's light that the game turns on at night: one of the Wales service park's portable lights (a plain
    /// StaticMeshActor in the host's persistent level, SM_PortableLightA, with an EnvLitEntityControllerBase of Type Rally:
    /// the game's lights manager lights it 19:00-07:00, its material's EnvLights_On). Its copies (LanternCell: the
    /// persistent level, from the game-props cells) carry the lantern's glass, Movable (so drawn), without its
    /// ServicePark tag.
    const string LanternCell = @"..\..\WalesS4HafrenSouth";
    const string LanternActor = "StaticMeshActor_UAID_B42E99C03511589D02_3d3e525db80efa5b_1925691788";

    static ActorClone.Edit Untagged(string actor) => (cls, name, d, slots, tail, schema) =>
        name == actor && slots.Any(x => x.Name == "Tags") ? ActorClone.With(d, slots, tail, schema, new() { ["Tags"] = null }) : d;

    /// The taken instances, each a copy of the host's START board actor carrying the instance's mesh, place, yaw and
    /// scale, its physics off; a lantern's glass a copy of LanternActor (its material nightLamp: lit when the game turns
    /// its lights on).
    static List<ActorClone.Spec> StockActors(LegacyPackage cell, JsonObject r, Dictionary<string, string> covers, string? nightLamp = null)
    {
        // a slot's material: a package as it is, a cover of ours by its material (no material for it: the mesh's own)
        string?[]? Mats(string?[]? m) => m?.Select(x => x is null ? null : x.StartsWith("cover:") ? covers.GetValueOrDefault(x[6..]) : x).ToArray();
        ActorClone.Edit? Tagged(string[]? tags) => tags is not { Length: > 0 } ? null : StockTags(cell, tags);
        var specs = _stock.Select(x => x.Lantern
            ? new ActorClone.Spec(LanternCell, LanternActor, x.Origin, Math.Atan2(x.X.Y, x.X.X) * 180 / Math.PI, "lantern", RootMesh: x.Mesh,
                Scale3: new Vector3(x.X.Length(), x.Y.Length(), x.Z.Length()), Movable: true, NoPhysics: true, Edit: Untagged(LanternActor),
                Materials: nightLamp is null ? null : [nightLamp])
            : new ActorClone.Spec(V1E5, PropActor, x.Origin,
                Math.Atan2(x.X.Y, x.X.X) * 180 / Math.PI, $"stock {x.Mesh[(x.Mesh.LastIndexOf('/') + 1)..]}", RootMesh: x.Mesh,
                Scale3: new Vector3(x.X.Length(), x.Y.Length(), x.Z.Length()), NoPhysics: !x.Physics, Edit: Tagged(x.Tags),
                Materials: Mats(x.Materials))).ToList();
        var props = _stock.Where(x => !x.Lantern).ToList();
        string Count(IEnumerable<StockInstance> l) => string.Join(", ", l.GroupBy(x => x.Mesh[(x.Mesh.LastIndexOf('/') + 1)..]).Select(g => $"{g.Key} x{g.Count()}"));
        r["stock_actors"] = $"{props.Count} of the game's meshes ({Count(props)}), each a copy of the host's START board actor with its mesh " +
                            $"swapped, its physics off but for {props.Count(x => x.Physics)} physics props ({Count(props.Where(x => x.Physics))}; " +
                            $"tagged: {props.Count(x => x.Tags is { Length: > 0 })})";
        int lanterns = _stock.Count - props.Count;
        if (lanterns > 0)
            r["lanterns"] = $"{lanterns} lanterns' glass, each a copy of the service park's portable light (lit 19:00-07:00 by the game), " +
                            (nightLamp is null ? "the plain cube (no night lamp material)" : $"its material {nightLamp}");
        return specs;
    }

    // a copy of one of the host's instanced-mesh containers holds three meshes' instances (its three components)
    const string ContainerCell = "3QNL7M8YURUHOOLI89WK0Y6SR", Container = "BC_InstancedMeshContainer_C_UAID_D8BBC1D9F0045E8302_1282365381";
    static readonly string[] ContainerParts = ["InstancedStaticMesh", "InstancedStaticMesh1", "InstancedStaticMesh2"];

    /// The taken instances in copies of the host's instanced-mesh container: three meshes to a container, each
    /// component's mesh and instances ours (its matrices relative to the container's root, at the instances' middle),
    /// its cached bounds dropped (the game works them out), the container's own record of what it holds emptied.
    static List<ActorClone.Spec> Instanced(LegacyPackage cell, JsonObject r)
    {
        var specs = new List<ActorClone.Spec>();
        if (_stock.Count == 0) return specs;
        var meshes = _stock.GroupBy(x => x.Mesh).OrderBy(g => g.Key).ToList();
        foreach (var three in meshes.Chunk(ContainerParts.Length))
        {
            var all = three.SelectMany(g => g).ToList();
            var root = new Vector3(all.Average(x => x.Origin.X), all.Average(x => x.Origin.Y), all.Average(x => x.Origin.Z));
            var extra = new Dictionary<string, List<int>>();
            int MeshImport(string mesh)
            {
                int pk = cell.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (mesh, 0));
                return cell.FindOrAddImport(("/Script/Engine", 0), ("StaticMesh", 0), pk, (mesh[(mesh.LastIndexOf('/') + 1)..], 0));
            }
            byte[] Edit(string cls, string name, byte[] d, List<UnvWalker.Slot> slots, int tail, CUE4Parse.MappingsProvider.Struct schema)
            {
                if (cls == "BC_InstancedMeshContainer_C")
                {
                    // its own record of what it holds (the Blueprint builds its components from it): ours. An element: the
                    // header (5 fields, the material zero), the mesh, location (world), rotation (pitch, yaw, roll), scale
                    using var rs = new MemoryStream();
                    var rw = new BinaryWriter(rs);
                    rw.Write(all.Count);
                    var meshIds = new List<int>();
                    foreach (var g2 in three)
                    {
                        int mi = MeshImport(g2.Key);
                        meshIds.Add(mi);
                        foreach (var x in g2)
                        {
                            rw.Write((ushort)0x0B80); rw.Write((byte)0x02);
                            rw.Write(mi);
                            rw.Write((double)x.Origin.X); rw.Write((double)x.Origin.Y); rw.Write((double)x.Origin.Z);
                            rw.Write(0.0); rw.Write(Math.Atan2(x.X.Y, x.X.X) * 180 / Math.PI); rw.Write(0.0);
                            double sc = x.X.Length();
                            rw.Write(sc); rw.Write(sc); rw.Write(sc);
                        }
                    }
                    rw.Flush();
                    extra[name] = meshIds;
                    return ActorClone.With(d, slots, tail, schema, new() { ["InstancesRecord"] = rs.ToArray() });
                }
                if (cls != "InstancedStaticMeshComponent") return d;
                int part = Array.IndexOf(ContainerParts, name);
                var g = part >= 0 && part < three.Length ? three[part] : null;
                var vals = new Dictionary<string, byte[]?> { ["CachedBounds"] = null };
                if (g is not null)
                {
                    int mi = MeshImport(g.Key);
                    vals["StaticMesh"] = BitConverter.GetBytes(mi);
                    extra[name] = [mi];
                }
                // the native tail: object-guid flag, the static mesh component's 16 bytes, two int32 1, then the instances
                // (int32 128, count, 4x4 doubles each) and the custom data (int32 4, count 0) and an int32 0
                int t = tail;
                int n = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(t + 32));
                if (BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(t + 28)) != 128 || t + 36 + n * 128 + 12 != d.Length)
                    throw new InvalidDataException($"{name}: unexpected instanced static mesh data");
                using var ms = new MemoryStream();
                var w = new BinaryWriter(ms);
                w.Write(d.AsSpan(t, 28));
                var list = g?.ToList() ?? [];
                w.Write(128); w.Write(list.Count);
                foreach (var x in list)
                {
                    var o = x.Origin - root;
                    foreach (var v in new[] { x.X, x.Y, x.Z }) { w.Write((double)v.X); w.Write((double)v.Y); w.Write((double)v.Z); w.Write(0.0); }
                    w.Write((double)o.X); w.Write((double)o.Y); w.Write((double)o.Z); w.Write(1.0);
                }
                w.Write(d.AsSpan(d.Length - 12));
                w.Flush();
                var props = ActorClone.With(d, slots, tail, schema, vals);
                return [.. props.AsSpan(0, props.Length - (d.Length - tail)), .. ms.ToArray()];
            }
            specs.Add(new ActorClone.Spec(ContainerCell, Container, root, 0, $"instanced {string.Join(", ", three.Select(g => $"{g.Key[(g.Key.LastIndexOf('/') + 1)..]} x{g.Count()}"))}",
                                          Edit: Edit, ExtraCbs: extra));
        }
        r["instanced"] = $"{_stock.Count} instances of {meshes.Count} of the game's meshes in {specs.Count} copies of {Container} ({ContainerCell})";
        return specs;
    }

    // ---- the game's crowds ----------------------------------------------------------------------------------------------

    const string Spawner = "BC_CrowdSystemSpawnerBakedActor_C";
    const double CrowdCell = 1200;          // spectators within one 12 m square are one crowd
    const int CrowdMax = 30;                // people in one crowd at most

    /// One of the host's spectators: their element of a crowd spawner's BakedSpawnData.Elements (who they are, what they
    /// hold, their clothes, animation and attributes), its names by string, where its Transform is.
    sealed record Person(byte[] Bytes, List<(int pos, string name)> Names, List<UnvWalker.Slot> Slots);

    /// Every spectator of the host's crowd spawners (in the cells under cellsDir that have one), in cell and spawner order.
    static List<Person> HostPeople(ActorClone.Sources src, string cellsDir, out (string cell, string actor) template)
    {
        var people = new List<Person>();
        template = default;
        var marker = System.Text.Encoding.ASCII.GetBytes(Spawner);
        foreach (var file in Directory.GetFiles(cellsDir, "*.umap").Order())
        {
            if (File.ReadAllBytes(file).AsSpan().IndexOf(marker) < 0) continue;
            var cell = Path.GetFileNameWithoutExtension(file);
            var s = src.Get(cell);
            var pkg = s.Pkg; var w = s.W;
            for (int e = 0; e < pkg.ExportCount; e++)
            {
                if (pkg.ExportClass(e) != Spawner) continue;
                if (template.cell is null) template = (cell, pkg.ExportName(e));
                var d = pkg.GetExportData(e);
                int p = 0;
                w.Refs.Clear();
                var slot = w.Block(d, ref p, w.Schema(Spawner)).FirstOrDefault(x => x.Name == "BakedSpawnData" && !x.Zero);
                if (slot is null) continue;
                p = slot.Start;
                var data = w.Schema("CrowdSystemSpawnData");
                foreach (var sl in Unv.ReadHeader(d, ref p))
                {
                    if (sl.Zero) continue;
                    data.TryGetValue(sl.Index, out var info);
                    if (info!.Name != "Elements") { w.ValueAt(d, ref p, info.MappingType); continue; }
                    int n = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
                    for (int k = 0; k < n; k++)
                    {
                        int start = p;
                        w.Refs.Clear();
                        var es = w.Block(d, ref p, w.Schema("CrowdSystemSpawnElementData"));
                        if (w.Refs.Any(r => r.Kind == UnvWalker.K.Obj)) continue;       // (none expected: by name only)
                        var names = w.Refs.Select(r => (r.Pos - start, pkg.Names[BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(r.Pos))])).ToList();
                        if (names.Any(x => x.Item2 == "Umbrella")) continue;            // (a dry day: no umbrellas up)
                        people.Add(new Person(d[start..p], names,
                            es.Select(x => x with { Start = x.Start - start, End = x.End - start }).ToList()));
                    }
                }
            }
        }
        return people;
    }

    /// crowd-copy --cell <legacy cell .umap> --from <the host's legacy cells> --spots <json: [[x, y, z, yaw], ...] UE cm, deg>
    /// --out <dir>: the game's crowds at those spots (a try of Place's crowds on a cell by hand).
    public static int CrowdCli(Options o)
    {
        using var provider = Program.Open(o);
        var cellPath = o.Named["cell"];
        var cell = new LegacyPackage(cellPath);
        var src = new ActorClone.Sources(o.Named["from"], provider);
        var spots = JsonNode.Parse(File.ReadAllText(o.Named["spots"]))!.AsArray()
            .Select(a => { var v = a!.AsArray().Select(x => x!.GetValue<double>()).ToArray(); return (new Vector3((float)v[0], (float)v[1], (float)v[2]), v[3]); }).ToList();
        var r = new JsonObject();
        r["copies"] = ActorClone.Run(cell, Crowds(cell, src, o.Named["from"], spots, r), src);
        cell.SaveTo(Path.Combine(o.Out!, Path.GetFileName(cellPath)));
        Console.WriteLine(r.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// A spectator's Attributes (CrowdSystemAttributes { 0 AttributesMap: Map<Name, Name> }) with one more attribute
    /// (name index key, value index none: as the game's own, "None").
    static byte[] WithAttribute(byte[] a, int key, int none)
    {
        int p = 0;
        var hs = Unv.ReadHeader(a, ref p);
        // (anything else: left as it is, the spectator's flare the game's purple)
        if (hs.Count != 1 || hs[0].Index != 0 || hs[0].Zero || BinaryPrimitives.ReadInt32LittleEndian(a.AsSpan(p)) != 0) return a;
        int n = BinaryPrimitives.ReadInt32LittleEndian(a.AsSpan(p + 4));
        var b = new byte[a.Length + 16];
        a.CopyTo(b, 0);
        BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(p + 4), n + 1);
        BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(a.Length), key);
        BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(a.Length + 8), none);
        return b;
    }

    /// FTransform as an unversioned block: rotation (yaw only), translation, unit scale.
    static byte[] TransformBlock(double yawDeg, double x, double y, double z)
    {
        using var ms = new MemoryStream();
        var bw = new BinaryWriter(ms);
        Unv.WriteHeader(bw, [new(0, false), new(1, false), new(2, false)]);
        double h = yawDeg * Math.PI / 360;
        bw.Write(0.0); bw.Write(0.0); bw.Write(Math.Sin(h)); bw.Write(Math.Cos(h));
        bw.Write(x); bw.Write(y); bw.Write(z);
        bw.Write(1.0); bw.Write(1.0); bw.Write(1.0);
        bw.Flush();
        return ms.ToArray();
    }

    /// The game's crowds at stagegen's spectator spots (UE cm, yaw deg): the spots grouped into crowds, each a copy of
    /// one of the host's crowd spawners with its spectators replaced by one host spectator per spot, in turn.
    static List<ActorClone.Spec> Crowds(LegacyPackage cell, ActorClone.Sources src, string cellsDir, List<(Vector3 pos, double yaw)> spots, JsonObject r)
    {
        var specs = new List<ActorClone.Spec>();
        if (spots.Count == 0) return specs;
        var host = HostPeople(src, cellsDir, out var template);
        if (host.Count == 0 || template.cell is null) { r["crowds"] = "no crowd spawners in the host's cells"; return specs; }
        var groups = spots.GroupBy(sp => ((int)Math.Floor(sp.pos.X / CrowdCell), (int)Math.Floor(sp.pos.Y / CrowdCell)))
            .SelectMany(g => g.Chunk(CrowdMax)).ToList();
        var w = src.Get(template.cell).W;
        int next = 0, nflare = 0;
        var flares = new JsonArray();
        foreach (var g in groups)
        {
            var root = new Vector3(g.Average(x => x.pos.X), g.Average(x => x.pos.Y), g.Average(x => x.pos.Z));
            float radius = g.Max(x => Vector3.Distance(x.pos, root)) + 150;
            var who = g.Select(_ => host[next++ % host.Count]).ToList();
            // the ones with a smoke flare: a colour's marker each in turn, the game's purple one turn in seven
            // (CrowdFlares: an attribute their animation list asks for); where they stand noted (UE cm)
            var mark = new string?[g.Length];
            for (int k = 0; k < g.Length; k++)
                if (who[k].Names.Any(x => x.name == "Smoke"))
                {
                    int c = nflare++ % (CrowdFlares.Colours.Length + 1);
                    mark[k] = c < CrowdFlares.Colours.Length ? CrowdFlares.Marker(CrowdFlares.Colours[c].Name) : null;
                    flares.Add(new JsonArray(Math.Round(g[k].pos.X), Math.Round(g[k].pos.Y), Math.Round(g[k].pos.Z), mark[k] ?? "purple"));
                }
            byte[] Edit(string cls, string _, byte[] d, List<UnvWalker.Slot> slots, int tail, CUE4Parse.MappingsProvider.Struct schema)
            {
                if (cls == "CrowdSystemRuntime")
                    return ActorClone.With(d, slots, tail, schema, new() { ["BoundsRadius"] = BitConverter.GetBytes(radius) });
                if (cls != Spawner) return d;
                var slot = slots.First(x => x.Name == "BakedSpawnData");
                // BakedSpawnData rebuilt: its other fields as they were, Elements ours
                var data = w.Schema("CrowdSystemSpawnData");
                int p = slot.Start;
                var parts = new List<(int index, byte[] bytes)>();
                foreach (var sl in Unv.ReadHeader(d, ref p))
                {
                    if (sl.Zero) continue;
                    data.TryGetValue(sl.Index, out var info);
                    int a = p;
                    w.ValueAt(d, ref p, info!.MappingType);
                    if (info.Name != "Elements") { parts.Add((sl.Index, d[a..p])); continue; }
                    using var ems = new MemoryStream();
                    var ew = new BinaryWriter(ems);
                    ew.Write(g.Length);
                    for (int k = 0; k < g.Length; k++)
                    {
                        var person = who[k];
                        var b = (byte[])person.Bytes.Clone();
                        foreach (var (pos, name) in person.Names) BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(pos), cell.AddExportName(name));
                        var rel = g[k].pos - root;
                        var items = person.Slots.Select(x => (x.Index, x.Zero, bytes: x.Name == "Transform"
                            ? TransformBlock(g[k].yaw, rel.X, rel.Y, rel.Z)
                            : x.Name == "Attributes" && !x.Zero && mark[k] is { } m
                            ? WithAttribute(b[x.Start..x.End], cell.AddExportName(m), cell.AddExportName("None"))
                            : b[x.Start..x.End])).ToList();
                        Unv.WriteHeader(ew, items.Select(x => new Unv.Slot(x.Index, x.Zero)).ToList());
                        foreach (var x in items) if (!x.Zero) ew.Write(x.bytes);
                    }
                    ew.Flush();
                    parts.Add((sl.Index, ems.ToArray()));
                }
                using var ms = new MemoryStream();
                var bw = new BinaryWriter(ms);
                Unv.WriteHeader(bw, parts.Select(x => new Unv.Slot(x.index, false)).ToList());
                foreach (var x in parts) bw.Write(x.bytes);
                bw.Flush();
                return ActorClone.With(d, slots, tail, schema, new() { ["BakedSpawnData"] = ms.ToArray() });
            }
            specs.Add(new ActorClone.Spec(template.cell, template.actor, root, 0, "crowd", Edit: Edit));
        }
        r["crowds"] = $"{spots.Count} spectators in {groups.Count} crowds (each a copy of {template.actor} of {template.cell}), " +
                      $"from the host's {host.Count} spectators in turn";
        r["crowd_smoke_flares"] = flares;
        return specs;
    }

    // ---- the barriers' covers ---------------------------------------------------------------------------------------------

    const string BarrierMesh = "acr/Content/Props/ServicePark/CrowdBarrier1/SM_CrowdBarrierWithCover.uasset";
    const string CoverOrm = "/Game/Props/ServicePark/CrowdBarrier1/T_CrowdBarrierCover1_L", CoverNormal = "/Game/Props/ServicePark/CrowdBarrier1/T_CrowdBarrierCover1_N";

    /// The stage's barrier covers (render/barrier_covers/<name>.dds, stagegen: each a cover's picture at its
    /// proportions) as materials for the game's crowd barrier's cover slot: each picture painted into the cover's UV
    /// layout (PaintCover), with the game's cover ORM and normal maps by path. -> {name: material package}.
    static Dictionary<string, string> CoverMaterials(StageBuild.Ir ir, DefaultFileProvider provider, Dr2Materials mats, JsonObject r)
    {
        var res = new Dictionary<string, string>();
        var dir = Path.Combine(ir.Dir, "render", "barrier_covers");
        var wanted = _stock.SelectMany(x => x.Materials ?? []).Where(m => m is not null && m.StartsWith("cover:")).Select(m => m![6..]).ToHashSet();
        if (wanted.Count == 0) return res;
        Layout? layout = null;
        foreach (var name in wanted.OrderBy(x => x))
        {
            var f = Path.Combine(dir, name + ".dds");
            if (!File.Exists(f)) { Console.WriteLine($"barrier covers: no {f}"); continue; }
            layout ??= CoverLayout(provider);
            var rgba = PaintCover(layout, new Dds(f), out int S);
            var tex = mats.Texture("barrier_" + name, Dds.Fmt.BC1, false, S, S, Bc1Mips(rgba, S));
            res[name] = mats.Mic("barrier_" + name, tex, CoverOrm, CoverNormal);
        }
        r["barrier_covers"] = $"{res.Count} covers painted into SM_CrowdBarrierWithCover's cover ({string.Join(", ", res.Keys)})";
        return res;
    }

    /// The cover's triangles (section 0 of LOD 0): positions (cm) and UVs, and the cover's extent across and up.
    sealed record Layout(List<(Vector3 p, Vector2 uv)[]> Tris, float X0, float X1, float Z0, float Z1);

    static Layout CoverLayout(DefaultFileProvider provider)
    {
        var mesh = provider.LoadPackage(BarrierMesh).GetExports().OfType<CUE4Parse.UE4.Assets.Exports.StaticMesh.UStaticMesh>().First();
        var lod = mesh.RenderData!.LODs[0];
        var pos = lod.PositionVertexBuffer!.Verts;
        var uvb = lod.VertexBuffer!.UV;
        var idx = lod.IndexBuffer!;
        var sec = lod.Sections!.First(s => s.MaterialIndex == 0);
        var tris = new List<(Vector3, Vector2)[]>();
        for (int t = 0; t < sec.NumTriangles; t++)
            tris.Add(Enumerable.Range(0, 3).Select(k =>
            {
                int i = idx[(int)sec.FirstIndex + t * 3 + k];
                var u = uvb[i].UV[0];
                return (new Vector3(pos[i].X, pos[i].Y, pos[i].Z), new Vector2(u.U, u.V));
            }).ToArray());
        var all = tris.SelectMany(x => x).Select(x => x.Item1).ToList();
        return new Layout(tris, all.Min(p => p.X), all.Max(p => p.X), all.Min(p => p.Z), all.Max(p => p.Z));
    }

    /// A cover's picture painted into the cover's UV layout (1024 square): each side shows the picture upright and
    /// unmirrored to someone facing it (seen from -Y the picture's right is +X, from +Y it is -X: checked in game), its top at the cover's
    /// top; the gutters between the UV islands bled from their edges (for the mips).
    static byte[] PaintCover(Layout lay, Dds pic, out int size)
    {
        const int S = 1024;
        var px = pic.Decode(0) ?? throw new InvalidDataException("cover picture not decodable");
        int pw = pic.Width, ph = pic.Height;
        var rgba = new byte[S * S * 4];
        var set = new bool[S * S];
        foreach (var t in lay.Tris)
        {
            var n = Vector3.Cross(t[1].p - t[0].p, t[2].p - t[0].p);
            bool back = n.Y > 0;
            Vector2 T(int k) => new(t[k].uv.X * S, t[k].uv.Y * S);
            Vector2 a = T(0), b = T(1), c = T(2);
            float d = (b.X - a.X) * (c.Y - a.Y) - (c.X - a.X) * (b.Y - a.Y);
            if (MathF.Abs(d) < 1e-9f) continue;
            int xa = Math.Max(0, (int)MathF.Floor(MathF.Min(a.X, MathF.Min(b.X, c.X)))), xb = Math.Min(S - 1, (int)MathF.Ceiling(MathF.Max(a.X, MathF.Max(b.X, c.X))));
            int ya = Math.Max(0, (int)MathF.Floor(MathF.Min(a.Y, MathF.Min(b.Y, c.Y)))), yb = Math.Min(S - 1, (int)MathF.Ceiling(MathF.Max(a.Y, MathF.Max(b.Y, c.Y))));
            for (int y = ya; y <= yb; y++)
                for (int x = xa; x <= xb; x++)
                {
                    float qx = x + 0.5f, qy = y + 0.5f;
                    float l1 = ((qx - a.X) * (c.Y - a.Y) - (c.X - a.X) * (qy - a.Y)) / d, l2 = ((b.X - a.X) * (qy - a.Y) - (qx - a.X) * (b.Y - a.Y)) / d;
                    float l0 = 1 - l1 - l2;
                    if (l0 < -0.02f || l1 < -0.02f || l2 < -0.02f) continue;
                    var q = t[0].p * l0 + t[1].p * l1 + t[2].p * l2;
                    float u = (q.X - lay.X0) / (lay.X1 - lay.X0);
                    if (back) u = 1 - u;
                    float v = (lay.Z1 - q.Z) / (lay.Z1 - lay.Z0);
                    int sx = Math.Clamp((int)(u * pw), 0, pw - 1), sy = Math.Clamp((int)(v * ph), 0, ph - 1);
                    int so = (sy * pw + sx) * 4, o = (y * S + x) * 4;
                    rgba[o] = px[so]; rgba[o + 1] = px[so + 1]; rgba[o + 2] = px[so + 2]; rgba[o + 3] = 255;
                    set[y * S + x] = true;
                }
        }
        // bleed into the gutters: each unset texel takes an unset-free neighbour's colour, a few rings out
        for (int pass = 0; pass < 8; pass++)
        {
            var next = (bool[])set.Clone();
            for (int y = 0; y < S; y++)
                for (int x = 0; x < S; x++)
                {
                    if (set[y * S + x]) continue;
                    foreach (var (dx, dy) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                    {
                        int nx = x + dx, ny = y + dy;
                        if (nx < 0 || ny < 0 || nx >= S || ny >= S || !set[ny * S + nx]) continue;
                        Array.Copy(rgba, (ny * S + nx) * 4, rgba, (y * S + x) * 4, 4);
                        next[y * S + x] = true;
                        break;
                    }
                }
            set = next;
        }
        for (int i = 0; i < S * S; i++) if (!set[i]) { rgba[i * 4] = rgba[i * 4 + 1] = rgba[i * 4 + 2] = 16; rgba[i * 4 + 3] = 255; }
        size = S;
        return rgba;
    }

    /// barrier-cover --cover <render/barrier_covers/x.dds> --out <png>: a cover painted as CoverMaterials paints it.
    public static int BarrierCoverCli(Options o)
    {
        using var provider = Program.Open(o);
        var px = PaintCover(CoverLayout(provider), new Dds(o.Named["cover"]), out int s);
        Dds.WritePng(o.Out!, s, s, px);
        Console.WriteLine(o.Out);
        return 0;
    }

    /// BC1 with a mip chain (2x2 box filter) of a square RGBA picture.
    static List<byte[]> Bc1Mips(byte[] rgba, int S)
    {
        var mips = new List<byte[]>();
        int w = S;
        var cur = rgba;
        while (w >= 4)
        {
            mips.Add(Dds.EncodeBc1(cur, w, w));
            int nw = w / 2;
            var nx = new byte[nw * nw * 4];
            for (int y = 0; y < nw; y++)
                for (int x = 0; x < nw; x++)
                    for (int k = 0; k < 4; k++)
                        nx[(y * nw + x) * 4 + k] = (byte)((cur[((2 * y) * w + 2 * x) * 4 + k] + cur[((2 * y) * w + 2 * x + 1) * 4 + k] +
                                                           cur[((2 * y + 1) * w + 2 * x) * 4 + k] + cur[((2 * y + 1) * w + 2 * x + 1) * 4 + k] + 2) / 4);
            cur = nx; w = nw;
        }
        return mips;
    }

    const string GantryMaterial = "/Game/Props/RallyProps/Gantries/MI_RallyGantryWales";

    /// The gantries' own livery, when the stage brings its plate (render/gantry_plate.dds, stagegen: the location's plate
    /// turned a quarter clockwise): a texture painted in the game gantry's UV layout (read from SM_RallyGantry6m; every
    /// gantry and its legs share the layout) - the arch's faces black with red and white piping along its edges (from
    /// the arch's shape seen from the front, so the UV seams get none), its sides and top black, the plate on the plate,
    /// the metal grey - and a material with it as base colour and the gantry's own ORM and normal maps by path.
    /// Returns the material's package, or null.
    static string? Livery(StageBuild.Ir ir, DefaultFileProvider provider, Dr2Materials mats, JsonObject r)
    {
        var plateFile = Path.Combine(ir.Dir, "render", "gantry_plate.dds");
        if (!File.Exists(plateFile)) return null;
        var rgba = PaintLivery(provider, plateFile, r, out int S);
        // BC1 with a mip chain
        var mips = new List<byte[]>();
        int w = S;
        var cur = rgba;
        while (w >= 4)
        {
            mips.Add(Dds.EncodeBc1(cur, w, w));
            int nw = w / 2;
            var nx = new byte[nw * nw * 4];
            for (int y = 0; y < nw; y++)
                for (int x = 0; x < nw; x++)
                    for (int k = 0; k < 4; k++)
                        nx[(y * nw + x) * 4 + k] = (byte)((cur[((2 * y) * w + 2 * x) * 4 + k] + cur[((2 * y) * w + 2 * x + 1) * 4 + k] +
                                                           cur[((2 * y + 1) * w + 2 * x) * 4 + k] + cur[((2 * y + 1) * w + 2 * x + 1) * 4 + k] + 2) / 4);
            cur = nx; w = nw;
        }
        var tex = mats.Texture("gantry_livery", Dds.Fmt.BC1, false, S, S, mips);
        var mic = mats.Mic("gantry_livery", tex, "/Game/Props/RallyProps/Gantries/T_RallyGantry_L", "/Game/Props/RallyProps/Gantries/T_RallyGantry_N");
        r["livery"] = $"{mic}: {r["livery_paint"]}";
        return mic;
    }

    /// gantry-livery --plate <gantry_plate.dds> --out <png>: the gantries' livery as Place paints it (a look before a build).
    public static int LiveryCli(Options o)
    {
        using var provider = Program.Open(o);
        var r = new JsonObject();
        var px = PaintLivery(provider, o.Named["plate"], r, out int s);
        Dds.WritePng(o.Out!, s, s, px);
        Console.WriteLine($"{o.Out}: {r["livery_paint"]}");
        return 0;
    }

    static byte[] PaintLivery(DefaultFileProvider provider, string plateFile, JsonObject r, out int size)
    {
        var plate = new Dds(plateFile);
        var platePx = plate.Decode(0) ?? throw new InvalidDataException($"{plateFile}: not decodable");
        var mesh = provider.LoadPackage("acr/Content/Props/RallyProps/Gantries/SM_RallyGantry6m.uasset").GetExports()
            .OfType<CUE4Parse.UE4.Assets.Exports.StaticMesh.UStaticMesh>().First();
        var lod = mesh.RenderData!.LODs[0];
        var pos = lod.PositionVertexBuffer!.Verts;
        var uvb = lod.VertexBuffer!.UV;
        var idx = lod.IndexBuffer!;
        int nt = idx.Length / 3;
        const int S = 2048;
        // faces (|n.y| > 0.7) seen from the front: 1 cm cells, distance (cm) to the outline
        float x0 = pos.Min(p => p.X), x1 = pos.Max(p => p.X), z0 = pos.Min(p => p.Z), z1 = pos.Max(p => p.Z);
        int fw = (int)(x1 - x0) + 3, fh = (int)(z1 - z0) + 3;
        var front = new bool[fw * fh];
        Vector3 P(int t, int k) { var v = pos[idx[t * 3 + k]]; return new Vector3(v.X, v.Y, v.Z); }
        Vector2 U(int t, int k) { var u = uvb[idx[t * 3 + k]].UV[0]; return new Vector2(u.U, u.V); }
        bool IsFace(int t) { var n = Vector3.Normalize(Vector3.Cross(P(t, 1) - P(t, 0), P(t, 2) - P(t, 0))); return MathF.Abs(n.Y) > 0.7f; }
        static void Raster(Vector2 a, Vector2 b, Vector2 c, int w, int h, bool wrapY, Action<int, int, float, float, float> put)
        {
            int xa = (int)MathF.Floor(MathF.Min(a.X, MathF.Min(b.X, c.X))), xb = (int)MathF.Ceiling(MathF.Max(a.X, MathF.Max(b.X, c.X)));
            int ya = (int)MathF.Floor(MathF.Min(a.Y, MathF.Min(b.Y, c.Y))), yb = (int)MathF.Ceiling(MathF.Max(a.Y, MathF.Max(b.Y, c.Y)));
            float d = (b.X - a.X) * (c.Y - a.Y) - (c.X - a.X) * (b.Y - a.Y);
            if (MathF.Abs(d) < 1e-9f) return;
            for (int y = ya; y <= yb; y++)
                for (int x = Math.Max(0, xa); x <= Math.Min(w - 1, xb); x++)
                {
                    float px = x + 0.5f, py = y + 0.5f;
                    float l1 = ((px - a.X) * (c.Y - a.Y) - (c.X - a.X) * (py - a.Y)) / d, l2 = ((b.X - a.X) * (py - a.Y) - (px - a.X) * (b.Y - a.Y)) / d;
                    float l0 = 1 - l1 - l2;
                    const float e = -0.02f;
                    if (l0 < e || l1 < e || l2 < e) continue;
                    int yy = wrapY ? ((y % h) + h) % h : y;
                    if (yy < 0 || yy >= h) continue;
                    put(x, yy, l0, l1, l2);
                }
        }
        for (int t = 0; t < nt; t++)
            if (IsFace(t))
            {
                Vector2 F(int k) { var p = P(t, k); return new Vector2(p.X - x0 + 1, p.Z - z0 + 1); }
                Raster(F(0), F(1), F(2), fw, fh, false, (x, y, _, _, _) => front[y * fw + x] = true);
            }
        var dist = Chamfer(front, fw, fh);
        // the texture: class and colour per texel
        var rgba = new byte[S * S * 4];
        for (int i = 0; i < S * S; i++) { rgba[i * 4] = 10; rgba[i * 4 + 1] = 10; rgba[i * 4 + 2] = 11; rgba[i * 4 + 3] = 255; }
        var isPlate = new bool[S * S];
        void Set(int x, int y, (byte r, byte g, byte b) c) { int o = (y * S + x) * 4; rgba[o] = c.r; rgba[o + 1] = c.g; rgba[o + 2] = c.b; }
        (byte, byte, byte) black = (10, 10, 11), red = (227, 6, 19), white = (240, 240, 240), metal = (88, 92, 98);
        int faces = 0, plates = 0;
        for (int t = 0; t < nt; t++)
        {
            var c = (U(t, 0) + U(t, 1) + U(t, 2)) / 3;
            float shift = MathF.Floor(MathF.Min(U(t, 0).Y, MathF.Min(U(t, 1).Y, U(t, 2).Y)));
            Vector2 T(int k) => new(U(t, k).X * S, (U(t, k).Y - shift) * S);
            bool plateT = c.X > 0.335f && c.X < 0.56f && c.Y - MathF.Floor(c.Y) > 0.30f && c.Y - MathF.Floor(c.Y) < 0.82f;
            if (plateT) { plates++; Raster(T(0), T(1), T(2), S, S, true, (x, y, _, _, _) => isPlate[y * S + x] = true); continue; }
            if (c.X > 0.88f) { Raster(T(0), T(1), T(2), S, S, true, (x, y, _, _, _) => Set(x, y, metal)); continue; }
            if (!IsFace(t)) continue;                                // sides and top: black (the ground colour)
            faces++;
            var p0 = P(t, 0); var p1 = P(t, 1); var p2 = P(t, 2);
            Raster(T(0), T(1), T(2), S, S, true, (x, y, l0, l1, l2) =>
            {
                var q = p0 * l0 + p1 * l1 + p2 * l2;
                int fx = Math.Clamp((int)(q.X - x0 + 1), 0, fw - 1), fz = Math.Clamp((int)(q.Z - z0 + 1), 0, fh - 1);
                float dcm = dist[fz * fw + fx];
                Set(x, y, dcm < 5 ? white : dcm < 22 ? red : black);
            });
        }
        // the plate over its box (the turned picture: x along u, y along v)
        int px0 = S, px1 = -1, py0 = S, py1 = -1;
        for (int y = 0; y < S; y++) for (int x = 0; x < S; x++) if (isPlate[y * S + x]) { px0 = Math.Min(px0, x); px1 = Math.Max(px1, x); py0 = Math.Min(py0, y); py1 = Math.Max(py1, y); }
        if (px1 < 0) throw new InvalidDataException("gantry livery: no plate in the gantry's UV layout");
        for (int y = py0; y <= py1; y++)
            for (int x = px0; x <= px1; x++)
            {
                int sx = Math.Clamp((int)((x - px0 + 0.5) / (px1 - px0 + 1) * plate.Width), 0, plate.Width - 1);
                int sy = Math.Clamp((int)((y - py0 + 0.5) / (py1 - py0 + 1) * plate.Height), 0, plate.Height - 1);
                int so = (sy * plate.Width + sx) * 4, o = (y * S + x) * 4;
                rgba[o] = platePx[so]; rgba[o + 1] = platePx[so + 1]; rgba[o + 2] = platePx[so + 2];
            }
        r["livery_paint"] = $"{faces} face and {plates} plate triangles of SM_RallyGantry6m painted, plate box {px0}..{px1} x {py0}..{py1}";
        size = S;
        return rgba;
    }

    /// Distance (cells) from each set cell to the nearest unset one (3-4 chamfer, /3).
    static float[] Chamfer(bool[] m, int w, int h)
    {
        var d = new float[w * h];
        for (int i = 0; i < d.Length; i++) d[i] = m[i] ? 1e9f : 0;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                int i = y * w + x; if (d[i] == 0) continue;
                float v = d[i];
                if (x > 0) v = Math.Min(v, d[i - 1] + 3); else v = Math.Min(v, 3);
                if (y > 0) v = Math.Min(v, d[i - w] + 3); else v = Math.Min(v, 3);
                if (x > 0 && y > 0) v = Math.Min(v, d[i - w - 1] + 4);
                if (x < w - 1 && y > 0) v = Math.Min(v, d[i - w + 1] + 4);
                d[i] = v;
            }
        for (int y = h - 1; y >= 0; y--)
            for (int x = w - 1; x >= 0; x--)
            {
                int i = y * w + x; if (d[i] == 0) continue;
                float v = d[i];
                if (x < w - 1) v = Math.Min(v, d[i + 1] + 3); else v = Math.Min(v, 3);
                if (y < h - 1) v = Math.Min(v, d[i + w] + 3); else v = Math.Min(v, 3);
                if (x < w - 1 && y < h - 1) v = Math.Min(v, d[i + w + 1] + 4);
                if (x > 0 && y < h - 1) v = Math.Min(v, d[i + w - 1] + 4);
                d[i] = v;
            }
        for (int i = 0; i < d.Length; i++) d[i] /= 3;
        return d;
    }

    /// The stage's ground (collision.glb's up-facing triangles), UE cm.
    static Visuals.TopSurface Ground(StageBuild.Ir ir, StageBuild.Placement pl)
    {
        var top = new Visuals.TopSurface();
        foreach (var prim in new Glb(Path.Combine(ir.Dir, "collision.glb")).Primitives())
        {
            Vector3 V(uint i)
            {
                var p = pl.ToPhysics(prim.Positions[i * 3], prim.Positions[i * 3 + 1], prim.Positions[i * 3 + 2]);
                return new Vector3((float)(p.X * 100), (float)(p.Z * 100), (float)(p.Y * 100));
            }
            for (int t = 0; t + 2 < prim.Indices.Length; t += 3) top.Add(V(prim.Indices[t]), V(prim.Indices[t + 1]), V(prim.Indices[t + 2]));
        }
        return top;
    }

    /// render/game_props.json's mesh entries.
    public static List<Prop> For(StageBuild.Ir ir, StageBuild.Placement pl)
    {
        var props = new List<Prop>();
        var file = Path.Combine(ir.Dir, "render", "game_props.json");
        if (File.Exists(file))
            foreach (var p in JsonNode.Parse(File.ReadAllText(file))!.AsArray())
            {
                if (p?["mesh"] is null) continue;
                var pos = p["pos"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
                var ue = pl.ToUe(pos);
                double yaw = p["yaw"]?.GetValue<double>() ?? 0;
                double r = yaw * Math.PI / 180;
                props.Add(new Prop(p["mesh"]!.GetValue<string>(), new Vector3((float)ue.X, (float)ue.Y, (float)ue.Z),
                                   YawUe(pl, Math.Cos(r), Math.Sin(r)), p["scale"]?.GetValue<double>() ?? 1, p["why"]?.GetValue<string>() ?? "listed"));
            }
        return props;
    }

    /// UE yaw (deg) of a heading (dx, dz) in the stage.json frame: physics = R_y(theta) (dr2 - c) + t, UE X/Y = physics x/z.
    internal static double YawUe(StageBuild.Placement pl, double dx, double dz)
    {
        double r = pl.ThetaDeg * Math.PI / 180, c = Math.Cos(r), s = Math.Sin(r);
        double px = c * dx + s * dz, pz = -s * dx + c * dz;
        return Math.Atan2(pz, px) * 180 / Math.PI;
    }

    static int FindImport(LegacyPackage pkg, string classPackage, string className, int outer, string name)
    {
        for (int i = 0; i < pkg.ImportCount; i++)
            if (pkg.ImportName(i) == name && pkg.ImportClassName(i) == className && pkg.ImportClassPackage(i) == classPackage && pkg.ImportOuter(i) == outer)
                return -i - 1;
        return 0;
    }

    static int Import(LegacyPackage pkg, string classPackage, string className, int outer, string name)
    {
        int i = FindImport(pkg, classPackage, className, outer, name);
        return i != 0 ? i : pkg.AddImport(classPackage, className, outer, name);
    }

    static readonly byte[] Tail = Convert.FromHexString("0000000000000000000000000100000000000000");
    const int IdxStaticMesh = 4, IdxLocation = 163;   // RelativeLocation, RelativeRotation, RelativeScale3D: 163, 164, 165

    /// Adds the props to the cell as components of `ownerExport` (0-based) -> report.
    public static JsonObject Add(LegacyPackage cell, int ownerExport, IReadOnlyList<Prop> props)
    {
        var r = new JsonObject();
        if (props.Count == 0) return r;
        int engine = Import(cell, "/Script/CoreUObject", "Package", 0, "/Script/Engine");
        int cls = Import(cell, "/Script/CoreUObject", "Class", engine, "StaticMeshComponent");
        int cdo = Import(cell, "/Script/Engine", "StaticMeshComponent", engine, "Default__StaticMeshComponent");
        var meshes = new Dictionary<string, int>();
        var placed = new JsonArray();
        int n = 0;
        foreach (var p in props)
        {
            if (!meshes.TryGetValue(p.Mesh, out int mesh))
            {
                int pkgImp = Import(cell, "/Script/CoreUObject", "Package", 0, p.Mesh);
                meshes[p.Mesh] = mesh = Import(cell, "/Script/Engine", "StaticMesh", pkgImp, p.Mesh[(p.Mesh.LastIndexOf('/') + 1)..]);
            }
            using var ms = new MemoryStream();
            var w = new BinaryWriter(ms);
            // header: StaticMesh (4); skip to 163 (a fragment skips at most 127); RelativeLocation, Rotation, Scale3D
            w.Write((ushort)(IdxStaticMesh | (1 << 9)));
            int skip = IdxLocation - (IdxStaticMesh + 1);
            while (skip > 127) { w.Write((ushort)127); skip -= 127; }
            w.Write((ushort)(skip | 0x100 | (3 << 9)));
            w.Write(mesh);
            w.Write((double)p.PosUe.X); w.Write((double)p.PosUe.Y); w.Write((double)p.PosUe.Z);
            w.Write(0.0); w.Write(p.YawDeg); w.Write(0.0);                       // FRotator: pitch, yaw, roll
            w.Write(p.Scale); w.Write(p.Scale); w.Write(p.Scale);
            w.Write(Tail);
            w.Flush();
            int e = cell.AddExport(cls, cdo, ownerExport + 1, $"AcrxsGameProp_{n++}", 0, ms.ToArray(),
                                   [], [mesh], [cls, cdo], [ownerExport + 1]);
            placed.Add($"{p.Why}: {p.Mesh[(p.Mesh.LastIndexOf('/') + 1)..]} at ({p.PosUe.X / 100:0.#}, {p.PosUe.Y / 100:0.#}, {p.PosUe.Z / 100:0.#}) m, yaw {p.YawDeg:0}, export {e}");
        }
        r["owner"] = cell.ExportName(ownerExport);
        r["props"] = placed;
        r["meshes"] = new JsonArray(meshes.Keys.Select(k => (JsonNode)k).ToArray());
        Console.WriteLine($"game props by path: {props.Count} ({meshes.Count} meshes) as components of {cell.ExportName(ownerExport)}");
        return r;
    }
}
