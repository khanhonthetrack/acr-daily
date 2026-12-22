using System.Buffers.Binary;
using System.Numerics;
using System.Text.Json.Nodes;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.UE4.Objects.UObject;

namespace AcrRef;

/// Walks unversioned property data (UE 5.6 cooked, a legacy package's export data) by its schema (the usmap's, or a
/// Blueprint class's own properties read from the game), noting where package indices and names are and each top-level
/// property's bytes: what copying an object into another package needs.
internal sealed class UnvWalker(TypeMappings maps, Func<string, Struct?> extra)
{
    public enum K { Obj, Name }
    public readonly record struct Ref(int Pos, K Kind);
    public sealed record Slot(int Index, string Name, PropertyType Type, int Start, int End, bool Zero);

    public List<Ref> Refs { get; } = new();
    /// The name of the struct a package index stands for (an instanced struct's type).
    public Func<int, string?>? StructName { get; set; }
    readonly Dictionary<string, Struct?> _cache = new(StringComparer.OrdinalIgnoreCase);

    // structs with a native binary layout (their own Serialize), by size
    static readonly Dictionary<string, int> Native = new(StringComparer.OrdinalIgnoreCase)
    {
        ["Vector"] = 24, ["Vector3d"] = 24, ["Vector3f"] = 12, ["Rotator"] = 24, ["Rotator3d"] = 24, ["Rotator3f"] = 12,
        ["Vector2D"] = 16, ["Vector2f"] = 8, ["Vector4"] = 32, ["Vector4d"] = 32, ["Vector4f"] = 16, ["Quat"] = 32, ["Quat4d"] = 32,
        ["Quat4f"] = 16, ["Plane"] = 32, ["Color"] = 4, ["LinearColor"] = 16, ["Guid"] = 16, ["IntPoint"] = 8, ["IntVector"] = 12,
        ["Box"] = 49, ["Box3d"] = 49, ["Box2D"] = 33, ["Matrix"] = 128, ["FrameNumber"] = 4, ["Timespan"] = 8, ["DateTime"] = 8,
        ["NavAgentSelector"] = 4, ["Vector_NetQuantize"] = 24, ["Vector_NetQuantize10"] = 24, ["Vector_NetQuantize100"] = 24,
        ["Vector_NetQuantizeNormal"] = 24, ["PerPlatformFloat"] = 8, ["PerPlatformInt"] = 8, ["Sphere"] = 32,
    };

    public Struct Schema(string name, UStruct? u = null)
    {
        if (maps.Types.TryGetValue(name, out var s)) return s;
        if (!_cache.TryGetValue(name, out var x)) _cache[name] = x = u is not null ? new SerializedStruct(maps, u) : extra(name);
        return x ?? throw new InvalidDataException($"no schema for {name}");
    }

    /// The property index of a named property of s (own or a super's), or -1.
    public static int IndexOf(Struct s, string name)
    {
        int n = s.CountProperties(true);
        for (int i = 0; i < n; i++)
            if (s.TryGetValue(i, out var info) && info.Name == name) return i;
        return -1;
    }

    public List<Slot> Block(byte[] d, ref int p, Struct s)
    {
        var slots = Unv.ReadHeader(d, ref p);
        var res = new List<Slot>(slots.Count);
        foreach (var sl in slots)
        {
            if (!s.TryGetValue(sl.Index, out var info)) throw new InvalidDataException($"{s.Name}: no property {sl.Index}");
            int start = p;
            if (!sl.Zero) Value(d, ref p, info.MappingType, $"{s.Name}.{info.Name}");
            res.Add(new Slot(sl.Index, info.Name, info.MappingType, start, p, sl.Zero));
        }
        return res;
    }

    static int I32(byte[] d, ref int p) { int v = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4; return v; }
    void Obj(ref int p) { Refs.Add(new Ref(p, K.Obj)); p += 4; }
    void Name(ref int p) { Refs.Add(new Ref(p, K.Name)); p += 8; }
    static void FStr(byte[] d, ref int p) { int n = I32(d, ref p); p += n >= 0 ? n : -2 * n; }

    /// One value of type t at p (its package indices and names noted in Refs).
    public void ValueAt(byte[] d, ref int p, PropertyType t) => Value(d, ref p, t, t.Type);

    void Value(byte[] d, ref int p, PropertyType t, string path)
    {
        switch (t.Type)
        {
            case "BoolProperty": case "ByteProperty": case "Int8Property": p += 1; break;
            case "Int16Property": case "UInt16Property": p += 2; break;
            case "IntProperty": case "UInt32Property": case "FloatProperty": p += 4; break;
            case "Int64Property": case "UInt64Property": case "DoubleProperty": p += 8; break;
            case "EnumProperty":
                if (t.InnerType is null) p += 1; else Value(d, ref p, t.InnerType, path);
                break;
            case "NameProperty": Name(ref p); break;
            case "StrProperty": case "Utf8StrProperty": case "AnsiStrProperty": FStr(d, ref p); break;
            case "TextProperty": Text(d, ref p, path); break;
            case "ObjectProperty": case "ClassProperty": case "WeakObjectProperty": case "InterfaceProperty": Obj(ref p); break;
            case "LazyObjectProperty": p += 16; break;
            case "SoftObjectProperty": case "SoftClassProperty": SoftPath(d, ref p); break;
            case "StructProperty": Struct(d, ref p, t.StructType, t.Struct, path); break;
            case "ArrayProperty":
            {
                int n = I32(d, ref p);
                for (int i = 0; i < n; i++) Value(d, ref p, t.InnerType!, path + "[]");
                break;
            }
            case "SetProperty":
            {
                for (int pass = 0; pass < 2; pass++)
                {
                    int n = I32(d, ref p);
                    for (int i = 0; i < n; i++) Value(d, ref p, t.InnerType!, path + "{}");
                }
                break;
            }
            case "MapProperty":
            {
                int removed = I32(d, ref p);
                for (int i = 0; i < removed; i++) Value(d, ref p, t.InnerType!, path + "{k}");
                int n = I32(d, ref p);
                for (int i = 0; i < n; i++) { Value(d, ref p, t.InnerType!, path + "{k}"); Value(d, ref p, t.ValueType!, path + "{v}"); }
                break;
            }
            case "OptionalProperty":
                if (I32(d, ref p) != 0) Value(d, ref p, t.InnerType!, path + "?");
                break;
            case "DelegateProperty": Obj(ref p); Name(ref p); break;
            case "MulticastDelegateProperty": case "MulticastInlineDelegateProperty": case "MulticastSparseDelegateProperty":
            {
                int n = I32(d, ref p);
                for (int i = 0; i < n; i++) { Obj(ref p); Name(ref p); }
                break;
            }
            case "FieldPathProperty":
            {
                int n = I32(d, ref p);
                for (int i = 0; i < n; i++) Name(ref p);
                Obj(ref p);
                break;
            }
            default: throw new NotSupportedException($"{path}: property type {t.Type}");
        }
    }

    void SoftPath(byte[] d, ref int p) { Name(ref p); Name(ref p); FStr(d, ref p); }

    void Text(byte[] d, ref int p, string path)
    {
        p += 4;                                       // flags
        sbyte history = (sbyte)d[p++];
        switch (history)
        {
            case -1:
                if (I32(d, ref p) != 0) FStr(d, ref p);
                break;
            case 0: FStr(d, ref p); FStr(d, ref p); FStr(d, ref p); break;
            case 11: Name(ref p); FStr(d, ref p); break;
            default: throw new NotSupportedException($"{path}: FText history {history}");
        }
    }

    void Struct(byte[] d, ref int p, string name, UStruct? u, string path)
    {
        if (Native.TryGetValue(name, out int size)) { p += size; return; }
        switch (name)
        {
            case "SoftObjectPath": case "SoftClassPath": SoftPath(d, ref p); return;
            case "GameplayTagContainer":
            {
                int n = I32(d, ref p);
                for (int i = 0; i < n; i++) Name(ref p);
                return;
            }
            case "InstancedStruct":
            {
                // FInstancedStruct: the struct (package index), int32 size, then the struct's data
                int at = p;
                Obj(ref p);
                int len = I32(d, ref p), start = p;
                if (len <= 0) return;
                int idx = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at));
                var sname = StructName?.Invoke(idx) ?? throw new NotSupportedException($"{path}: instanced struct {idx} not resolved");
                Struct(d, ref p, sname, null, $"{path}<{sname}>");
                if (p != start + len) throw new InvalidDataException($"{path}<{sname}>: read {p - start} of {len} bytes");
                return;
            }
            case "PerQualityLevelInt": case "PerQualityLevelFloat":
                throw new NotSupportedException($"{path}: struct {name}");
        }
        Block(d, ref p, Schema(name, u));
    }
}

/// Copies actors (with their components and other subobjects, and any child actors they own) out of one of the game's
/// level cells into the stage's cell, at a new place: the game's own Blueprint actors (its marshals) referenced by path,
/// as they are in the game's own levels. Every package index in the copied data is re-pointed (imports copied as
/// chains, the copied objects to their copies, the source level to the stage's), every name re-entered in the stage's
/// name map; the actor's root component gets the new location and yaw; the new actors join the level's Actors array and
/// its preload dependencies.
internal static class ActorClone
{
    /// One copy: the source cell and actor, the root component's new location (UE cm) and yaw (pitch and roll 0), and
    /// optionally a uniform scale and another static mesh for the root (package path).
    internal sealed record Spec(string Cell, string Actor, Vector3 PosUe, double YawDeg, string Why, double Scale = 1, string? RootMesh = null,
                                Edit? Edit = null, Vector3? Scale3 = null, Dictionary<string, List<int>>? ExtraCbs = null,
                                bool Movable = false, bool NoPhysics = false, string?[]? Materials = null,
                                Dictionary<string, byte[]?>? RootValues = null);

    /// A last change to a copied object's data (not the root component's), its names and package indices already the
    /// stage cell's: (class, the object's name, data, its top-level properties as read in the source, where its native
    /// tail starts, its schema) -> data. ExtraCbs: more CreateBeforeSerialization dependencies by object name (what an
    /// edit made it reference).
    internal delegate byte[] Edit(string cls, string name, byte[] data, List<UnvWalker.Slot> slots, int tail, Struct schema);

    /// The data with these top-level properties set (replaced, or added in index order; null: left out), the rest as it was.
    public static byte[] With(byte[] d, List<UnvWalker.Slot> slots, int tail, Struct schema, Dictionary<string, byte[]?> values) =>
        SetSlots(d, slots, tail, schema, values);

    /// The game's legacy cells the copies come from, read once each.
    internal sealed class Sources(string cellsDir, DefaultFileProvider provider)
    {
        readonly Dictionary<string, Source> _s = new();
        public Source Get(string cell)
        {
            if (_s.TryGetValue(cell, out var src)) return src;
            var maps = provider.MappingsForGame ?? throw new InvalidOperationException("no usmap mappings");
            var pkg = new LegacyPackage(Path.Combine(cellsDir, cell + ".umap"));
            return _s[cell] = new Source
            {
                Pkg = pkg,
                W = new UnvWalker(maps, cls => BlueprintSchema(pkg, cls, provider, maps))
                { StructName = i => i < 0 ? pkg.ImportName(-i - 1) : i > 0 ? pkg.ExportName(i - 1) : null },
            };
        }

        /// Where an actor stands: its root component's RelativeLocation (UE cm), RelativeRotation (pitch, yaw, roll) and
        /// the class of its root's static mesh import, if any.
        public (Vector3 loc, Vector3 rot, string cls) Root(string cell, string actor)
        {
            var src = Get(cell);
            var s = src.Pkg;
            int a = Enumerable.Range(0, s.ExportCount).Single(e => s.ExportName(e) == actor);
            int root = RootOf(src, a);
            var d = s.GetExportData(root);
            int p = 0;
            src.W.Refs.Clear();
            var slots = src.W.Block(d, ref p, src.W.Schema(s.ExportClass(root)));
            Vector3 V(string name)
            {
                var sl = slots.FirstOrDefault(x => x.Name == name && !x.Zero);
                return sl is null ? Vector3.Zero : new Vector3((float)BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start)),
                    (float)BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start + 8)), (float)BinaryPrimitives.ReadDoubleLittleEndian(d.AsSpan(sl.Start + 16)));
            }
            return (V("RelativeLocation"), V("RelativeRotation"), s.ExportClass(a));
        }
    }

    static int RootOf(Source src, int actor)
    {
        var s = src.Pkg;
        var d = s.GetExportData(actor);
        int p = 0;
        src.W.Refs.Clear();
        var slot = src.W.Block(d, ref p, src.W.Schema(s.ExportClass(actor))).FirstOrDefault(x => x.Name == "RootComponent" && !x.Zero)
            ?? throw new InvalidDataException($"{s.ExportName(actor)}: no RootComponent");
        return BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(slot.Start)) - 1;
    }

    /// actor-copy --cell <legacy cell .umap> --from <dir of the game's legacy cells> --specs <json> --out <dir>
    ///   specs: [{"cell": "0QY7...", "actor": "BC_Marshal_C_UAID_...", "pos": [x, y, z] (UE cm), "yaw": deg}]
    public static int Cli(Options o)
    {
        using var provider = Program.Open(o);
        var cellPath = o.Named["cell"];
        var cell = new LegacyPackage(cellPath);
        var specs = JsonNode.Parse(File.ReadAllText(o.Named["specs"]))!.AsArray().Select(x =>
        {
            var p = x!["pos"]!.AsArray().Select(v => v!.GetValue<double>()).ToArray();
            return new Spec(x["cell"]!.GetValue<string>(), x["actor"]!.GetValue<string>(), new Vector3((float)p[0], (float)p[1], (float)p[2]),
                            x["yaw"]?.GetValue<double>() ?? 0, x["why"]?.GetValue<string>() ?? "test");
        }).ToList();
        var r = Run(cell, specs, new Sources(o.Named["from"], provider));
        cell.SaveTo(Path.Combine(o.Out!, Path.GetFileName(cellPath)));
        Console.WriteLine(r.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    /// unv-walk --cell <legacy package> --export <name>: its top-level properties as the walker reads them.
    public static int WalkCli(Options o)
    {
        using var provider = Program.Open(o);
        var maps = provider.MappingsForGame!;
        var pkg = new LegacyPackage(o.Named["cell"]);
        var w = new UnvWalker(maps, cls => BlueprintSchema(pkg, cls, provider, maps))
        { StructName = i => i < 0 ? pkg.ImportName(-i - 1) : i > 0 ? pkg.ExportName(i - 1) : null };
        int e = Enumerable.Range(0, pkg.ExportCount).First(x => pkg.ExportName(x) == o.Named["export"]);
        var d = pkg.GetExportData(e);
        Console.WriteLine($"{pkg.ExportName(e)} ({pkg.ExportClass(e)}), {d.Length} bytes");
        int p = 0;
        var schema = w.Schema(pkg.ExportClass(e));
        var slots = Unv.ReadHeader(d, ref p);
        Console.WriteLine($"header: {slots.Count} slots, values from {p}");
        foreach (var sl in slots)
        {
            schema.TryGetValue(sl.Index, out var info);
            Console.WriteLine($"  {sl.Index,4} {info?.Name} : {info?.MappingType.Type}<{info?.MappingType.StructType ?? info?.MappingType.InnerType?.Type}> {(sl.Zero ? "zero" : "")}");
        }
        try
        {
            p = 0;
            foreach (var s in w.Block(d, ref p, schema))
                Console.WriteLine($"  {s.Index,4} {s.Name} [{s.Start}..{s.End}) {Convert.ToHexString(d.AsSpan(s.Start, Math.Min(48, s.End - s.Start)))}");
            Console.WriteLine($"end {p}; tail {Convert.ToHexString(d.AsSpan(p))}");
        }
        catch (Exception x) { Console.WriteLine(x.Message); }
        return 0;
    }

    static IReadOnlyDictionary<string, string>? _replace;

    internal sealed class Source
    {
        public required LegacyPackage Pkg;
        public required UnvWalker W;
    }

    /// replace: game objects the copies reference that are swapped for others (package path -> package path of an object
    /// of the same class and name as its package's last part), e.g. the gantries' material for the stage's own.
    public static JsonObject Run(LegacyPackage dst, IReadOnlyList<Spec> specs, Sources sources, IReadOnlyDictionary<string, string>? replace = null)
    {
        _replace = replace;
        var report = new JsonArray();
        int dstLevel = Enumerable.Range(0, dst.ExportCount).Single(e => dst.ExportName(e) == "PersistentLevel" && dst.ExportClass(e) == "Level");
        int dstWorld = dst.ExportOuter(dstLevel) - 1;
        var newActors = new List<int>();             // 1-based indices of the copies that are level actors
        int n = 0;
        UnvWalker? any = null;
        foreach (var spec in specs)
        {
            var src = sources.Get(spec.Cell);
            any ??= src.W;
            var (_, actors, line) = Copy(dst, src, spec, dstLevel, dstWorld, n++);
            newActors.AddRange(actors);
            report.Add(line);
        }
        AddToLevel(dst, dstLevel, newActors, any);
        Console.WriteLine($"game actors copied: {specs.Count} ({newActors.Count} level actors)");
        return new JsonObject { ["copies"] = report, ["level_actors_added"] = newActors.Count };
    }

    /// A Blueprint class's schema: the class import's package loaded from the game (its own properties, then the native
    /// parent's from the usmap).
    internal static Struct? BlueprintSchema(LegacyPackage pkg, string cls, DefaultFileProvider provider, TypeMappings maps)
    {
        for (int i = 0; i < pkg.ImportCount; i++)
        {
            if (pkg.ImportName(i) != cls || pkg.ImportOuter(i) >= 0) continue;
            string path = pkg.ImportName(-pkg.ImportOuter(i) - 1);
            if (!path.StartsWith("/Game/")) continue;
            var p = provider.LoadPackage("acr/Content/" + path["/Game/".Length..] + ".uasset");
            var u = p.GetExports().OfType<UStruct>().FirstOrDefault(x => x.Name == cls);
            if (u is not null) return new SerializedStruct(maps, u);
        }
        return null;
    }

    static (List<int> all, List<int> actors, string line) Copy(LegacyPackage dst, Source src, Spec spec, int dstLevel, int dstWorld, int tag)
    {
        var s = src.Pkg;
        int actor = Enumerable.Range(0, s.ExportCount).Single(e => s.ExportName(e) == spec.Actor);
        int srcLevel = s.ExportOuter(actor) - 1;
        if (s.ExportName(srcLevel) != "PersistentLevel") throw new InvalidDataException($"{spec.Actor} is not a level actor");
        int srcWorld = s.ExportOuter(srcLevel) - 1;

        // what to copy: the actor, every object inside it, and what those reference (child actors and theirs), never
        // the level, the world or other actors' objects
        var walks = new Dictionary<int, (List<UnvWalker.Ref> refs, List<UnvWalker.Slot> slots, int tail, Struct schema)>();
        (List<UnvWalker.Ref>, List<UnvWalker.Slot>, int, Struct) Walk(int e)
        {
            if (walks.TryGetValue(e, out var w)) return w;
            var d = s.GetExportData(e);
            src.W.Refs.Clear();
            var schema = src.W.Schema(s.ExportClass(e));
            int p = 0;
            var slots = src.W.Block(d, ref p, schema);
            if (d.Length - p < 4 || !Unv.AllZero(d.AsSpan(p, 4)))
                throw new InvalidDataException($"{s.ExportName(e)} ({s.ExportClass(e)}): properties end at {p} of {d.Length}, no object-guid flag after them");
            return walks[e] = (src.W.Refs.ToList(), slots, p, schema);
        }
        var set = new SortedSet<int>();
        var queue = new Queue<int>();
        void Take(int e)
        {
            if (e == srcLevel || e == srcWorld || set.Contains(e)) return;
            string cls = s.ExportClass(e);
            if (cls is "Level" or "World" or "Model" or "WorldSettings") return;
            set.Add(e); queue.Enqueue(e);
        }
        Take(actor);
        while (queue.Count > 0)
        {
            int e = queue.Dequeue();
            for (int x = 0; x < s.ExportCount; x++) if (s.ExportOuter(x) == e + 1) Take(x);
            var d = s.GetExportData(e);
            foreach (var r in Walk(e).Item1)
                if (r.Kind == UnvWalker.K.Obj && BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(r.Pos)) is > 0 and var v) Take(v - 1);
            foreach (var dep in s.ExportDeps(e)) if (dep.index > 0) Take(dep.index - 1);
        }
        var order = set.ToList();
        int baseIndex = dst.ExportCount;
        var newIdx = order.Select((e, k) => (e, k)).ToDictionary(x => x.e, x => baseIndex + 1 + x.k);

        var imports = new Dictionary<int, int>();
        int Import(int i)
        {
            if (imports.TryGetValue(i, out int v)) return v;
            int outer = s.ImportOuter(i);
            if (outer < 0 && _replace is not null && s.ImportOuter(-outer - 1) == 0 && _replace.TryGetValue(s.ImportName(-outer - 1), out var with))
            {
                // an object swapped for the stage's own (same class, named as its package)
                var (_, cn0, _) = s.ImportFNames(i);
                var (cp0, _, _) = s.ImportFNames(i);
                int pk = dst.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (with, 0));
                return imports[i] = dst.FindOrAddImport(cp0, cn0, pk, (with[(with.LastIndexOf('/') + 1)..], 0));
            }
            int o = outer < 0 ? Import(-outer - 1) : outer == 0 ? 0 : throw new InvalidDataException($"import {s.ImportName(i)} inside an export");
            var (cp, cn, on) = s.ImportFNames(i);
            int opt = BinaryPrimitives.ReadInt32LittleEndian(s.ImportEntry(i).AsSpan(28));
            return imports[i] = dst.FindOrAddImport(cp, cn, o, on, opt);
        }
        int Map(int v)
        {
            if (v == 0) return 0;
            if (v < 0) return Import(-v - 1);
            int e = v - 1;
            if (newIdx.TryGetValue(e, out int ni)) return ni;
            if (e == srcLevel) return dstLevel + 1;
            if (e == srcWorld) return dstWorld + 1;
            throw new InvalidDataException($"{spec.Actor}: reference to {s.ExportName(e)} ({s.ExportClass(e)}), which is not copied");
        }

        // the root component: the actor's RootComponent
        int root = RootOf(src, actor);
        if (!set.Contains(root)) throw new InvalidDataException($"{spec.Actor}: its root component is not copied");
        int rootMeshImport = 0;
        var rootMatImports = new List<int>();

        var actors = new List<int>();
        var all = new List<int>();
        foreach (int e in order)
        {
            var (refs, slots, tail, schema) = Walk(e);
            var d = (byte[])s.GetExportData(e).Clone();
            foreach (var r in refs)
            {
                if (r.Kind == UnvWalker.K.Obj) BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(r.Pos), Map(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(r.Pos))));
                else BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(r.Pos), dst.AddExportName(s.Names[BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(r.Pos))]));
            }
            if (e == root)
            {
                var loc = new byte[24];
                BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(0), spec.PosUe.X);
                BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(8), spec.PosUe.Y);
                BinaryPrimitives.WriteDoubleLittleEndian(loc.AsSpan(16), spec.PosUe.Z);
                var rot = new byte[24];
                BinaryPrimitives.WriteDoubleLittleEndian(rot.AsSpan(8), spec.YawDeg);
                var vals = new Dictionary<string, byte[]?> { ["RelativeLocation"] = loc, ["RelativeRotation"] = rot };
                var s3 = spec.Scale3 ?? new Vector3((float)spec.Scale);
                if (s3 != Vector3.One)
                {
                    var sc = new byte[24];
                    BinaryPrimitives.WriteDoubleLittleEndian(sc.AsSpan(0), s3.X);
                    BinaryPrimitives.WriteDoubleLittleEndian(sc.AsSpan(8), s3.Y);
                    BinaryPrimitives.WriteDoubleLittleEndian(sc.AsSpan(16), s3.Z);
                    vals["RelativeScale3D"] = sc;
                }
                // a plain static mesh actor's root is Static: copied into the stage's cell (no built lighting for it) it
                // is not drawn; Movable it is (as the game's own physics props are)
                if (spec.Movable) vals["Mobility"] = [2];
                if (spec.NoPhysics)
                {
                    // the game's physics prop as a plain prop: no collision (its profile NoCollision), not simulated
                    var bi = src.W.Schema("BodyInstance");
                    int ce = UnvWalker.IndexOf(bi, "CollisionEnabled"), cp = UnvWalker.IndexOf(bi, "CollisionProfileName"), sp = UnvWalker.IndexOf(bi, "bSimulatePhysics");
                    using var bs = new MemoryStream();
                    var bw = new BinaryWriter(bs);
                    Unv.WriteHeader(bw, new[] { new Unv.Slot(ce, true), new Unv.Slot(cp, false), new Unv.Slot(sp, true) }.OrderBy(x => x.Index).ToList());
                    bw.Write(dst.AddExportName("NoCollision")); bw.Write(0);
                    bw.Flush();
                    vals["BodyInstance"] = bs.ToArray();
                }
                if (spec.RootMesh is { } mesh)
                {
                    int pk = dst.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (mesh, 0));
                    int mi = dst.FindOrAddImport(("/Script/Engine", 0), ("StaticMesh", 0), pk, (mesh[(mesh.LastIndexOf('/') + 1)..], 0));
                    vals["StaticMesh"] = BitConverter.GetBytes(mi);
                    rootMeshImport = mi;
                }
                if (spec.Materials is { } slots0)
                {
                    // the mesh's slots' materials (MaterialInstanceConstants by package; null: the mesh's own)
                    using var ms = new MemoryStream();
                    var mw = new BinaryWriter(ms);
                    mw.Write(slots0.Length);
                    foreach (var m in slots0)
                    {
                        if (m is null) { mw.Write(0); continue; }
                        int pk = dst.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (m, 0));
                        int mi = dst.FindOrAddImport(("/Script/Engine", 0), ("MaterialInstanceConstant", 0), pk, (m[(m.LastIndexOf('/') + 1)..], 0));
                        mw.Write(mi);
                        rootMatImports.Add(mi);
                    }
                    mw.Flush();
                    vals["OverrideMaterials"] = ms.ToArray();
                }
                if (spec.RootValues is { } more0) foreach (var (k, v) in more0) vals[k] = v;
                d = SetSlots(d, slots, tail, schema, vals);
            }
            else if (spec.Edit is { } edit) d = edit(s.ExportClass(e), s.ExportName(e), d, slots, tail, schema);
            bool isActor = s.ExportOuter(e) - 1 == srcLevel;
            var (name, number) = s.ExportFName(e);
            if (isActor)
            {
                // an actor's native tail: object-guid flag, int32 1, its label (FString), its actor guid (16 bytes), 16 zero
                // bytes: the copy gets a guid of its own (from the stage cell's name, the copy's number and the source)
                int t = d.Length - (s.GetExportData(e).Length - tail) + 4;
                if (BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(t)) != 1) throw new InvalidDataException($"{s.ExportName(e)}: unexpected actor tail");
                int len = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(t + 4));
                int g = t + 8 + (len >= 0 ? len : -2 * len);
                if (g + 32 != d.Length) throw new InvalidDataException($"{s.ExportName(e)}: unexpected actor tail length");
                var guid = System.Security.Cryptography.MD5.HashData(System.Text.Encoding.UTF8.GetBytes($"{dst.PackageName}|{tag}|{spec.Cell}|{s.ExportName(e)}"));
                guid.CopyTo(d, g);
            }
            // the copy of the actor named afresh; a child actor keeps its name (its parent component's) while the level
            // has no other of that name
            if (e == actor || Enumerable.Range(0, dst.ExportCount).Any(x => dst.ExportOuter(x) == dstLevel + 1 && dst.ExportFName(x) == (name, number)))
            {
                if (isActor) { name = $"AcrXsCopy{tag:D3}{(e == actor ? "" : $"c{all.Count}")}x"; number = 0; }
            }
            var deps = s.ExportDeps(e);
            int[] D(string kind) => deps.Where(x => x.kind == kind).Select(x => Map(x.index)).ToArray();
            var cbs = D("CBS");
            if (e == root && rootMeshImport != 0 && !cbs.Contains(rootMeshImport)) cbs = [.. cbs, rootMeshImport];
            if (e == root && rootMatImports.Count > 0) cbs = cbs.Concat(rootMatImports).Distinct().ToArray();
            if (spec.ExtraCbs is not null && spec.ExtraCbs.TryGetValue(s.ExportName(e), out var more)) cbs = cbs.Concat(more).Distinct().ToArray();
            int ni = dst.AddExport(Map(s.ExportClassIndex(e)), Map(s.ExportTemplateIndex(e)), Map(s.ExportOuter(e)), name, s.ExportFlags(e), d,
                                   D("SBS"), cbs, D("SBC"), D("CBC"), number);
            if (ni != newIdx[e]) throw new InvalidOperationException("export indices out of step");
            all.Add(ni);
            if (isActor) actors.Add(ni);
        }
        string line = $"{spec.Why}: {spec.Actor} ({s.ExportClass(actor)}) from cell {spec.Cell}, {order.Count} objects, " +
                      $"at ({spec.PosUe.X / 100:0.#}, {spec.PosUe.Y / 100:0.#}, {spec.PosUe.Z / 100:0.#}) m, yaw {spec.YawDeg:0}, exports {all[0]}..{all[^1]}";
        return (all, actors, line);
    }

    /// The data with these top-level properties set (replaced, or added in index order; null: every slot of that name
    /// left out), the rest as it was.
    static byte[] SetSlots(byte[] d, List<UnvWalker.Slot> slots, int tail, Struct schema, Dictionary<string, byte[]?> values)
    {
        var items = slots.Select(x => (x.Index, x.Zero, bytes: d.AsSpan(x.Start, x.End - x.Start).ToArray(), x.Name)).ToList();
        foreach (var (name, v) in values)
        {
            items.RemoveAll(x => x.Name == name);
            if (v is null) continue;
            int idx = UnvWalker.IndexOf(schema, name);
            if (idx < 0) throw new InvalidDataException($"{schema.Name} has no {name}");
            items.Add((idx, false, v, name));
        }
        items.Sort((a, b) => a.Index.CompareTo(b.Index));
        using var ms = new MemoryStream();
        var w = new BinaryWriter(ms);
        Unv.WriteHeader(w, items.Select(x => new Unv.Slot(x.Index, x.Zero)).ToList());
        foreach (var x in items) if (!x.Zero) w.Write(x.bytes);
        w.Write(d.AsSpan(tail));
        w.Flush();
        return ms.ToArray();
    }

    /// Appends the new actors to the level's Actors array (after its properties and object-guid flag) and to its
    /// CreateBeforeSerialization dependencies.
    static void AddToLevel(LegacyPackage dst, int level, List<int> actors, UnvWalker? w)
    {
        if (actors.Count == 0 || w is null) return;
        var d = dst.GetExportData(level);
        int p = 0;
        w.Refs.Clear();
        w.Block(d, ref p, w.Schema("Level"));
        if (!Unv.AllZero(d.AsSpan(p, 4))) throw new InvalidDataException("level: no object-guid flag after its properties");
        int at = p + 4;
        int count = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at));
        for (int i = 0; i < count; i++)
        {
            int v = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at + 4 + i * 4));
            if (v < 0 || v > dst.ExportCount || v > 0 && dst.ExportOuter(v - 1) != level + 1)
                throw new InvalidDataException($"level: entry {i} of the Actors array ({v}) is not one of its actors");
        }
        int end = at + 4 + count * 4;
        var nd = new byte[d.Length + actors.Count * 4];
        d.AsSpan(0, end).CopyTo(nd);
        BinaryPrimitives.WriteInt32LittleEndian(nd.AsSpan(at), count + actors.Count);
        for (int i = 0; i < actors.Count; i++) BinaryPrimitives.WriteInt32LittleEndian(nd.AsSpan(end + i * 4), actors[i]);
        d.AsSpan(end).CopyTo(nd.AsSpan(end + actors.Count * 4));
        dst.SetExportData(level, nd);
        var deps = dst.ExportDeps(level);
        int[] D(string kind) => deps.Where(x => x.kind == kind).Select(x => x.index).ToArray();
        dst.SetExportDeps(level, D("SBS"), D("CBS").Concat(actors).ToArray(), D("SBC"), D("CBC"));
    }
}
