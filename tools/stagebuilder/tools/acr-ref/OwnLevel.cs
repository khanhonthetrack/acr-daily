using System.Buffers.Binary;
using System.Text.Json;
using System.Text.Json.Nodes;
using CUE4Parse.MappingsProvider;

namespace AcrRef;

/// An export's top-level properties as walked: package-index and name positions, the slots, where its native tail starts.
internal sealed record UnvWalked(List<UnvWalker.Ref> Refs, List<UnvWalker.Slot> Slots, int Tail, Struct Schema);

/// A stage level of its own. The stage's persistent level (built from the host's) is rewritten with only what the game
/// needs to run a stage: its managers (physics, timing, sky, weather, replays, crowds, sound, ...), the service park as
/// moved into the stage, and the stage's one map section, always loaded, with streaming off. Everything of the host's
/// own scenery is left out: its trees, terrain, far scenery, buildings, decals, reflection captures, HLODs, level
/// script, lighting build data, texture streaming data and its other map sections. The kept objects are renumbered and
/// every package index in them re-pointed; imports nothing kept uses are left out.
internal static class OwnLevel
{
    // level actors never kept (the host's scenery and what only serves it)
    static readonly HashSet<string> DropClasses = new(StringComparer.Ordinal)
    {
        "WorldPartitionHLOD", "BP_TreelinesContainer_C", "PCGWorldActor", "BC_PCG_Exclusion_C", "BC_MyhTurbineA_C",
        "CustomGrassRegisterer", "RuntimeVirtualTextureVolume", "EnvAudioVolume", "BoxReflectionCapture", "Actor",
    };
    // actors standing somewhere that are kept wherever they stand (gameplay points, the physics box, sound)
    static readonly HashSet<string> KeepAnywhere = new(StringComparer.Ordinal)
    {
        "PhysicsWorldBounds", "ServiceParkTargetPoint", "BC_RefuelZoneTargetPoint_C", "AcrTargetPoint", "BC_MusicTargetPoint_C",
        "ManagedAmbientSound", "BC_PlayerStartsManager_C", "WorldSettings", "WorldDataLayers",
    };
    // what the host's scenery is made of outside the service park
    static readonly HashSet<string> SceneryClasses = new(StringComparer.Ordinal)
    {
        "StaticMeshActor", "DecalActor", "SpotLight", "RectLight", "PointLight", "WeatherOcclusionVolume",
    };
    const double Reach = 8000;                         // cm round the service park's target point (as ServicePark moves it)

    /// baked-maps <BakedData .uasset (legacy)>: its colliders' counts and data-layer stride maps (key: {index, num}...).
    public static int BakedMapsCli(Options o)
    {
        var pkg = new LegacyPackage(o.Positional[0]);
        var d = File.ReadAllBytes(Path.ChangeExtension(o.Positional[0], ".uexp"));
        var (cols, _, simpleStart) = BakedEdit.ParseColliders(d);
        var (mapStart, meshMap, simpleMapStart) = BakedEdit.LocateMaps(d, simpleStart);
        int p = simpleMapStart;
        var simpleMap = BakedEdit.ReadMap(d, ref p);
        Console.WriteLine($"mesh colliders {cols.Count}, simple entries {BitConverter.ToInt32(d, simpleStart)}");
        foreach (var (what, map) in new[] { ("mesh", meshMap), ("simple", simpleMap) })
            foreach (var e in map)
                Console.WriteLine($"  {what} {pkg.NameAt(e.NameIndex, e.NameNumber)}: {string.Join(" ", e.Strides.Select(s => $"{{{s.Index},{s.Num}}}"))}");
        return 0;
    }

    /// own-level --level <the stage's persistent level .umap (legacy)> --cell <its map section's name> [--out <.umap>]
    ///           [--report <json>] [--dry 1]
    public static int Cli(Options o)
    {
        var level = o.Named["level"];
        var outPath = o.Out ?? level;
        var r = Build(o, level, o.Named["cell"], outPath, o.Named.GetValueOrDefault("dry") is "1" or "true");
        var json = r.ToJsonString(new JsonSerializerOptions { WriteIndented = true });
        if (o.Named.GetValueOrDefault("report") is { } rp) File.WriteAllText(rp, json);
        Console.WriteLine(json.Length > 6000 ? json[..6000] + "\n..." : json);
        return 0;
    }

    public static JsonObject Build(Options o, string levelPath, string keepCell, string outPath, bool dry)
    {
        var pkg = new LegacyPackage(levelPath);
        using var provider = Program.Open(o);
        var maps = provider.MappingsForGame ?? throw new InvalidOperationException("no usmap mappings");
        var w = new UnvWalker(maps, cls => ActorClone.BlueprintSchema(pkg, cls, provider, maps))
        { StructName = i => i < 0 ? pkg.ImportName(-i - 1) : i > 0 ? pkg.ExportName(i - 1) : null };
        int n = pkg.ExportCount;
        var r = new JsonObject { ["package"] = pkg.PackageName, ["exports_before"] = n, ["imports_before"] = pkg.ImportCount };

        var data = new byte[n][];
        for (int e = 0; e < n; e++) data[e] = pkg.GetExportData(e);
        var walks = new UnvWalked?[n];
        UnvWalked Walk(int e)
        {
            if (walks[e] is { } x) return x;
            w.Refs.Clear();
            var schema = w.Schema(pkg.ExportClass(e));
            int p = 0;
            var slots = w.Block(data[e], ref p, schema);
            return walks[e] = new UnvWalked(w.Refs.ToList(), slots, p, schema);
        }
        void Edit(int e, Dictionary<string, byte[]?> values)
        {
            var wk = Walk(e);
            data[e] = ActorClone.With(data[e], wk.Slots, wk.Tail, wk.Schema, values);
            walks[e] = null;
        }
        int I32(int e, int at) => BinaryPrimitives.ReadInt32LittleEndian(data[e].AsSpan(at));
        UnvWalker.Slot? SlotOf(int e, string name) => Walk(e).Slots.FirstOrDefault(s => s.Name == name && !s.Zero);

        var children = new List<int>[n];
        for (int e = 0; e < n; e++) children[e] = new();
        for (int e = 0; e < n; e++) if (pkg.ExportOuter(e) > 0) children[pkg.ExportOuter(e) - 1].Add(e);

        int level = Enumerable.Range(0, n).Single(e => pkg.ExportName(e) == "PersistentLevel" && pkg.ExportClass(e) == "Level");
        int world = pkg.ExportOuter(level) - 1;
        if (pkg.ExportClass(world) != "World") throw new InvalidDataException("the level's outer is not the world");

        // the level's native tail: object-guid flag, Actors, URL, Model, ModelComponents, LevelScriptActor, then nothing
        var lt = LevelTail.Read(data[level], Walk(level).Tail);
        var actors = lt.Actors.Where(v => v > 0).Select(v => v - 1).ToList();
        int scriptActor = lt.ScriptActor - 1;

        // where each actor stands: its root component's location, and what it is attached to
        (double[]? loc, int parent) Stand(int a)
        {
            try
            {
                var rs = SlotOf(a, "RootComponent");
                if (rs is null) return (null, -1);
                int c = I32(a, rs.Start) - 1;
                if (c < 0) return (null, -1);
                var ls = SlotOf(c, "RelativeLocation");
                var ap = SlotOf(c, "AttachParent");
                int parent = -1;
                if (ap is not null && I32(c, ap.Start) is > 0 and var pv)
                {
                    parent = pv - 1;
                    while (parent >= 0 && pkg.ExportOuter(parent) - 1 != level) parent = pkg.ExportOuter(parent) - 1;
                }
                double[]? l = ls is null ? null : [BinaryPrimitives.ReadDoubleLittleEndian(data[c].AsSpan(ls.Start)),
                    BinaryPrimitives.ReadDoubleLittleEndian(data[c].AsSpan(ls.Start + 8)), BinaryPrimitives.ReadDoubleLittleEndian(data[c].AsSpan(ls.Start + 16))];
                return (l, parent);
            }
            catch (Exception) { return (null, -1); }
        }
        var stand = actors.ToDictionary(a => a, Stand);
        int park = actors.Single(a => pkg.ExportClass(a) == "ServiceParkTargetPoint");
        var pl = stand[park].loc ?? throw new InvalidDataException("the service park's target point stands nowhere");

        // which actors stay
        // test switches (OWNLEVEL_MODE): A keep every actor, W leave the world partition as it is, L leave the level's own data
        var mode = Environment.GetEnvironmentVariable("OWNLEVEL_MODE") ?? "";
        bool keepAllActors = mode.Contains('A'), noWp = mode.Contains('W'), noLevelEdits = mode.Contains('L');
        if (mode != "") r["test_mode"] = mode;
        var keepActor = new Dictionary<int, bool>();
        var why = new SortedDictionary<string, int>();
        void Note(string k) => why[k] = why.GetValueOrDefault(k) + 1;
        foreach (int a in actors)
        {
            string cls = pkg.ExportClass(a);
            var (l, parent) = stand[a];
            bool stay;
            if (a == scriptActor && noLevelEdits) { stay = true; Note("kept (test): the level script"); }
            else if (a == scriptActor) { stay = false; Note("dropped: the host's level script"); }
            else if (keepAllActors && cls != "WorldPartitionHLOD") { stay = true; Note($"kept (test): {cls}"); }
            else if (DropClasses.Contains(cls)) { stay = false; Note($"dropped: {cls}"); }
            else if (KeepAnywhere.Contains(cls)) { stay = true; Note($"kept anywhere: {cls}"); }
            else if (parent >= 0) { stay = true; Note("attached (follows its parent)"); }
            else if (l is null || (l[0] == 0 && l[1] == 0 && l[2] == 0)) { stay = true; Note($"kept (manager): {cls}"); }
            else if (Math.Sqrt((l[0] - pl[0]) * (l[0] - pl[0]) + (l[1] - pl[1]) * (l[1] - pl[1])) <= Reach) { stay = true; Note($"kept (service park): {cls}"); }
            else if (SceneryClasses.Contains(cls)) { stay = false; Note($"dropped (scenery): {cls}"); }
            else { stay = true; Note($"kept (stands elsewhere): {cls}"); }
            keepActor[a] = stay;
        }
        // attached actors follow what they are attached to
        for (bool changed = true; changed;)
        {
            changed = false;
            foreach (int a in actors)
                if (keepActor[a] && stand[a].parent >= 0 && keepActor.TryGetValue(stand[a].parent, out bool pk) && !pk) { keepActor[a] = false; changed = true; Note("dropped: attached to a dropped actor"); }
        }
        r["actors"] = new JsonObject(why.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));

        // dropped outright: those actors, the other map sections and their streaming objects, with all inside them
        var dropped = new bool[n];
        void DropTree(int e) { if (dropped[e]) return; dropped[e] = true; foreach (int c in children[e]) DropTree(c); }
        foreach (var (a, k) in keepActor) if (!k) DropTree(a);
        int cellsDropped = 0, keptCell = -1;
        for (int e = 0; e < n; e++)
        {
            string cls = pkg.ExportClass(e);
            if (cls == "WorldPartitionRuntimeLevelStreamingCell")
            {
                if (pkg.ExportName(e) == keepCell) keptCell = e; else if (!noWp) { DropTree(e); cellsDropped++; }
            }
            else if (!noWp && cls == "WorldPartitionLevelStreamingDynamic" && pkg.ExportName(e) != "WorldPartitionLevelStreaming_" + keepCell) DropTree(e);
        }
        if (keptCell < 0) throw new InvalidDataException($"no map section {keepCell}");
        r["map_sections_dropped"] = cellsDropped;

        // ---- edits (before the walk for references, so it sees them) ----
        // the level: no level script, no lighting build data, no texture streaming data of the host's
        if (!noLevelEdits)
            Edit(level, new() { ["LevelScriptActor"] = null, ["MapBuildData"] = null, ["LevelBuildDataId"] = null,
                                ["StreamingTextureGuids"] = null, ["StreamingTextures"] = null });
        {
            var t = LevelTail.Read(data[level], Walk(level).Tail);
            data[level] = t.With(data[level], t.Actors.Where(v => v > 0 && keepActor.GetValueOrDefault(v - 1, true)).ToList(), scriptActor: noLevelEdits ? t.ScriptActor : 0);
            walks[level] = null;
        }
        // the host's baked lighting (the sun's precomputed shadow maps, the sky lights' irradiance probes) stays referenced
        // by path, as other stages made from scratch do: without it the game's sky light is unshaded and blue (tested
        // 2026-11-13, car interior and service park). OWNLEVEL_DROP_BAKED_LIGHT=1 leaves it out.
        if (Environment.GetEnvironmentVariable("OWNLEVEL_DROP_BAKED_LIGHT") == "1")
        {
            int sun = 0, sky = 0;
            for (int e = 0; e < n; e++)
            {
                if (dropped[e]) continue;
                string cls = pkg.ExportClass(e);
                if (cls == "DirectionalLightComponent" && SlotOf(e, "PrecomputedShadowsMaps") is not null)
                { Edit(e, new() { ["bUsePrecomputedShadows"] = [0], ["PrecomputedShadowsMaps"] = null }); sun++; }
                else if (cls == "SkyLightComponent" && SlotOf(e, "DMSHTextures") is not null)
                { Edit(e, new() { ["DMSHTextures"] = null, ["DMIndirectionMap"] = null, ["DMProbeZOffsetMap"] = null, ["DMNumBrickLODs"] = BitConverter.GetBytes(0) }); sky++; }
            }
            r["host_baked_light_off"] = $"{sun} sun(s), {sky} sky light(s)";
        }
        // streaming off, the one map section always loaded (as a stage built from scratch has it)
        int wp =Enumerable.Range(0, n).Single(e => pkg.ExportClass(e) == "WorldPartition");
        if (!noWp) {
        // (streaming stays as the host has it: the section streams in by the grid's loading range, as before)
        // the kept section's debug name: the stage's, not the host's
        foreach (int cd in children[keptCell].Where(x => pkg.ExportClass(x) == "WorldPartitionRuntimeCellDataSpatialHash"))
        {
            int t0 = Walk(cd).Tail + 4;
            int len = I32(cd, t0);
            if (len <= 1 || t0 + 4 + len != data[cd].Length) continue;
            var name = System.Text.Encoding.ASCII.GetString(data[cd], t0 + 4, len - 1);
            var host = name.Split("_MainGrid")[0];
            var stage = pkg.PackageName[(pkg.PackageName.LastIndexOf('/') + 1)..];
            var nn = stage + name[host.Length..];
            using var ms = new MemoryStream();
            ms.Write(data[cd], 0, t0);
            ms.Write(BitConverter.GetBytes(nn.Length + 1));
            ms.Write(System.Text.Encoding.ASCII.GetBytes(nn)); ms.WriteByte(0);
            data[cd] = ms.ToArray();
            walks[cd] = null;
            r["section_debug_name"] = $"{name} -> {nn}";
        }
        var grids = StreamingGrids.OneCell(pkg, w, data, Walk, keptCell);
        int hash = Enumerable.Range(0, n).Single(e => pkg.ExportClass(e) == "WorldPartitionRuntimeSpatialHash");
        Edit(hash, new() { ["StreamingGrids"] = grids.bytes });
        r["streaming_grids"] = grids.report;
        int policy = Enumerable.Range(0, n).Single(e => pkg.ExportClass(e) == "WorldPartitionLevelStreamingPolicy");
        r["streaming_policy"] = StreamingGrids.Policy(pkg, w, data, Walk, Edit, policy, keepCell);
        }

        // ---- what is kept: everything the world reaches, never what was dropped ----
        var keep = new bool[n];
        var queue = new Queue<int>();
        var nulled = new SortedDictionary<string, int>();
        void Take(int e) { if (e < 0 || e >= n || keep[e] || dropped[e]) return; keep[e] = true; queue.Enqueue(e); }
        var tails = new SortedDictionary<string, int>();
        var tailSample = new Dictionary<string, string>();
        // package indices in native tails (not the level's: its tail is rewritten whole)
        var tailRefs = new Dictionary<int, List<int>>();
        var rests = new SortedDictionary<string, int>();
        Take(world);
        while (queue.Count > 0)
        {
            int e = queue.Dequeue();
            foreach (int c in children[e]) Take(c);
            foreach (int x in new[] { pkg.ExportClassIndex(e), pkg.ExportSuperIndex(e), pkg.ExportTemplateIndex(e), pkg.ExportOuter(e) }) if (x > 0) Take(x - 1);
            foreach (var dep in pkg.ExportDeps(e)) if (dep.index > 0) Take(dep.index - 1);
            var wk = Walk(e);
            foreach (var rf in wk.Refs)
                if (rf.Kind == UnvWalker.K.Obj && I32(e, rf.Pos) is > 0 and var v) Take(v - 1);
            string cls = pkg.ExportClass(e);
            List<int>? at = null;
            string rest = "";
            if (e == level) { var t = LevelTail.Read(data[e], wk.Tail); foreach (var v in t.Actors.Append(t.Model).Concat(t.ModelComponents)) if (v > 0) Take(v - 1); continue; }
            else if (e == world) at = WorldTailRefs(data[e], wk.Tail);
            else if (cls == "Model") at = ModelRefs(data[e], wk.Tail);
            else at = TailRefs(data[e], wk.Tail, pkg.ExportOuter(e) - 1 == level, cls, pkg.Names.Count, pkg.ImportCount, n, out rest);
            if (at is null)
            {
                tails[cls] = tails.GetValueOrDefault(cls) + 1;
                if (!tailSample.ContainsKey(cls))
                    tailSample[cls] = $"{pkg.ExportName(e)}: {data[e].Length - wk.Tail} bytes: " + Convert.ToHexString(data[e].AsSpan(wk.Tail, Math.Min(120, data[e].Length - wk.Tail)));
                continue;
            }
            if (rest != "") rests[$"{cls}: {rest}"] = rests.GetValueOrDefault($"{cls}: {rest}") + 1;
            tailRefs[e] = at;
            foreach (int p in at) if (I32(e, p) > 0) Take(I32(e, p) - 1);
        }
        r["unknown_tails"] = new JsonObject(tails.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)$"{kv.Value}  {tailSample[kv.Key]}")));
        r["tail_data_kept_as_is"] = new JsonObject(rests.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        if (tails.Count > 0 && !dry) throw new InvalidDataException($"native data not understood: {string.Join(", ", tails.Keys)}");
        // who still imports a host package
        var hostImporters = new SortedDictionary<string, int>();
        for (int e = 0; e < n; e++)
        {
            if (!keep[e]) continue;
            foreach (var rf in Walk(e).Refs)
            {
                if (rf.Kind != UnvWalker.K.Obj) continue;
                int v = I32(e, rf.Pos);
                if (v >= 0) continue;
                int i = -v - 1;
                while (pkg.ImportOuter(i) < 0) i = -pkg.ImportOuter(i) - 1;
                var pn = pkg.ImportName(i);
                if (pn.Contains("BuiltData") || pn.Contains("BakedOcclusion") || pn.Contains("/Levels/"))
                {
                    var k = $"{pkg.ExportClass(e)} -> {pn}";
                    hostImporters[k] = hostImporters.GetValueOrDefault(k) + 1;
                }
            }
        }
        r["host_level_imports_by"] = new JsonObject(hostImporters.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));

        var kept = Enumerable.Range(0, n).Where(e => keep[e]).ToList();
        var newIndex = new int[n];
        Array.Fill(newIndex, -1);
        for (int k = 0; k < kept.Count; k++) newIndex[kept[k]] = k + 1;
        var byClass = new SortedDictionary<string, int>();
        for (int e = 0; e < n; e++) if (!keep[e]) { var c = pkg.ExportClass(e); byClass[c] = byClass.GetValueOrDefault(c) + 1; }
        r["exports_left_out"] = new JsonObject(byClass.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        r["exports_kept"] = kept.Count;

        // ---- imports: only those the kept objects use (with their outers) ----
        var usedImports = new SortedSet<int>();
        void UseImport(int v) { while (v < 0 && usedImports.Add(-v - 1)) v = pkg.ImportOuter(-v - 1); }
        int Map(int v, string what, int from)
        {
            if (v < 0) { UseImport(v); return v; }
            if (v == 0) return 0;
            if (newIndex[v - 1] > 0) return newIndex[v - 1];
            string k = $"{pkg.ExportClass(from)} -> {pkg.ExportClass(v - 1)} ({what})";
            nulled[k] = nulled.GetValueOrDefault(k) + 1;
            return 0;
        }
        var newData = new Dictionary<int, byte[]>();
        var deps = new Dictionary<int, int[][]>();
        // an import of the host's lighting build data (only the level used it, through MapBuildData)
        bool BuiltData(int v)
        {
            int i = -v - 1;
            while (pkg.ImportOuter(i) < 0) i = -pkg.ImportOuter(i) - 1;
            return pkg.ImportName(i).EndsWith("_BuiltData", StringComparison.Ordinal);
        }
        foreach (int e in kept)
        {
            var d = (byte[])data[e].Clone();
            var wk = Walk(e);
            foreach (var rf in wk.Refs)
                if (rf.Kind == UnvWalker.K.Obj)
                    BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(rf.Pos), Map(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(rf.Pos)), "property", e));
            if (e == level)
            {
                var t = LevelTail.Read(d, wk.Tail);
                d = t.With(d, t.Actors.Select(v => Map(v, "Actors", e)).Where(v => v != 0).ToList(), model: Map(t.Model, "Model", e),
                           components: t.ModelComponents.Select(v => Map(v, "ModelComponents", e)).ToList(), scriptActor: Map(t.ScriptActor, "LevelScriptActor", e));
            }
            else if (tailRefs.TryGetValue(e, out var tr))
                foreach (int at in tr) BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(at), Map(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at)), "native", e));
            newData[e] = d;
            var ds = pkg.ExportDeps(e);
            deps[e] = new[] { "SBS", "CBS", "SBC", "CBC" }.Select(kind => ds.Where(x => x.kind == kind).Select(x => x.index)
                .Where(v => v < 0 ? !BuiltData(v) : v > 0 && newIndex[v - 1] > 0).Select(v => { if (v < 0) UseImport(v); return v < 0 ? v : newIndex[v - 1]; }).Distinct().ToArray()).ToArray();
            foreach (int x in new[] { pkg.ExportClassIndex(e), pkg.ExportSuperIndex(e), pkg.ExportTemplateIndex(e), pkg.ExportOuter(e) })
                if (x < 0) UseImport(x); else if (x > 0 && newIndex[x - 1] < 0) throw new InvalidDataException($"{pkg.ExportName(e)}: its class, template or outer {pkg.ExportName(x - 1)} is not kept");
        }
        r["references_cleared"] = new JsonObject(nulled.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));

        // renumber the imports (the kept data hold only those the walk found, plus the class/template/outer chains)
        var importList = usedImports.ToList();
        var newImport = new Dictionary<int, int>();
        for (int k = 0; k < importList.Count; k++) newImport[importList[k]] = -(k + 1);
        int MapImport(int v) => v < 0 ? newImport[-v - 1] : v;
        foreach (int e in kept)
        {
            var d = newData[e];
            var wk = Walk(e);
            foreach (var rf in wk.Refs)
                if (rf.Kind == UnvWalker.K.Obj) BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(rf.Pos), MapImport(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(rf.Pos))));
            if (tailRefs.TryGetValue(e, out var tr))
                foreach (int at in tr) BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(at), MapImport(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at))));
            deps[e] = deps[e].Select(a => a.Select(MapImport).ToArray()).ToArray();
        }
        r["imports_kept"] = importList.Count;
        var importsLeftOut = Enumerable.Range(0, pkg.ImportCount).Where(i => !usedImports.Contains(i) && pkg.ImportClassName(i) == "Package")
            .Select(i => pkg.ImportName(i)).Where(s => s.Contains("Wales", StringComparison.OrdinalIgnoreCase) || s.Contains("Hafren", StringComparison.OrdinalIgnoreCase)).ToList();
        r["welsh_packages_no_longer_imported"] = importsLeftOut.Count;
        var stillWelsh = importList.Where(i => pkg.ImportClassName(i) == "Package").Select(i => pkg.ImportName(i))
            .Where(s => s.Contains("Wales", StringComparison.OrdinalIgnoreCase) || s.Contains("Hafren", StringComparison.OrdinalIgnoreCase)).ToList();
        r["welsh_packages_still_imported"] = new JsonArray(stillWelsh.Select(s => (JsonNode?)s).ToArray());

        // bulk data (data resources) the kept objects use
        var bulk = BulkUse(pkg, kept, newData, k => Walk(k).Tail);
        r["bulk"] = bulk.report;

        if (!dry)
        {
            var exports = kept.Select(e => new LegacyPackage.RebuiltExport(
                MapImport(Map(pkg.ExportClassIndex(e), "class", e)), MapImport(Map(pkg.ExportSuperIndex(e), "super", e)),
                MapImport(Map(pkg.ExportTemplateIndex(e), "template", e)), MapImport(Map(pkg.ExportOuter(e), "outer", e)),
                e, newData[e], deps[e][0], deps[e][1], deps[e][2], deps[e][3])).ToList();
            pkg.WriteRebuilt(outPath, exports, importList, bulk.table, bulk.ubulk, i => MapImport(-(i + 1)));
            r["written"] = outPath;
        }
        return r;
    }

    /// An export's tail is plain: the object-guid flag only (an object), or an actor's (object-guid flag, 1, its label,
    /// its guid, 16 zero bytes).
    static bool PlainTail(byte[] d, int tail, bool isActor)
    {
        if (d.Length == tail + 4 && Unv.AllZero(d.AsSpan(tail))) return true;
        if (!isActor || d.Length < tail + 12 || !Unv.AllZero(d.AsSpan(tail, 4)) || BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(tail + 4)) != 1) return false;
        int len = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(tail + 8));
        int g = tail + 12 + (len >= 0 ? len : -2 * len);
        return g + 32 == d.Length;
    }

    /// Package indices in an object's native tail, or null when it is not understood. Known: a plain tail; a BodySetup's
    /// (guid, cooked flag, cooked data: no package indices); the world partition's (a flag, then its streaming policy);
    /// a runtime cell's data (its debug name); and the list most components carry after the object-guid flag: count,
    /// then per entry a class (package index), a property name (FName) and 16 zero bytes. What follows that list (a
    /// static mesh component's LOD data, instance data) holds no package indices and is kept as it is (rest says how much).
    static List<int>? TailRefs(byte[] d, int tail, bool isActor, string cls, int names, int imports, int exports, out string rest)
    {
        rest = "";
        int I(int at) => BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(at));
        if (PlainTail(d, tail, isActor)) return new();
        if (d.Length < tail + 8 || !Unv.AllZero(d.AsSpan(tail, 4))) return null;
        switch (cls)
        {
            case "BodySetup": rest = "cooked collision"; return new();
            case "WorldPartition": return d.Length == tail + 12 && I(tail + 4) == 1 ? [tail + 8] : null;
            case "WorldPartitionRuntimeCellDataSpatialHash": rest = "debug name"; return new();
        }
        int p = tail + 4;
        int c = I(p); p += 4;
        if (c < 0 || d.Length < p + 28L * c) return null;
        var res = new List<int>();
        for (int i = 0; i < c; i++, p += 28)
        {
            int v = I(p), name = I(p + 4);
            if (v == 0 || v < -imports || v > exports || name < 0 || name >= names || !Unv.AllZero(d.AsSpan(p + 12, 16))) return null;
            res.Add(p);
        }
        if (p != d.Length) rest = "data after the list";
        return res;
    }

    /// The world's tail: object-guid flag, PersistentLevel, ExtraReferencedObjects, StreamingLevels (positions of the
    /// package indices).
    static List<int> WorldTailRefs(byte[] d, int tail)
    {
        var res = new List<int>();
        int p = tail + 4;
        res.Add(p); p += 4;
        for (int k = 0; k < 2; k++)
        {
            int c = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            for (int i = 0; i < c; i++) { res.Add(p); p += 4; }
        }
        if (p != d.Length) throw new InvalidDataException($"world: tail ends at {p} of {d.Length}");
        return res;
    }

    /// A model's (BSP) package indices: each surface's material and actor. Layout after the properties: object-guid
    /// flag, strip flags (2 bytes), bounds (7 doubles), the vectors, points and nodes (bulk arrays: element size, count,
    /// data), then the surfaces (count, 56 bytes each: material, poly flags, base, normal, texture U and V, brush poly,
    /// actor, plane (4 floats), light map scale, lightmass index), then the vertices (a bulk array of 24-byte elements).
    static List<int> ModelRefs(byte[] d, int tail)
    {
        int p = tail + 4 + 2 + 56;
        for (int k = 0; k < 3; k++)
        {
            int size = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)), count = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p + 4));
            p += 8 + size * count;
        }
        int surfs = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
        var res = new List<int>();
        for (int s = 0; s < surfs; s++) { res.Add(p); res.Add(p + 28); p += 56; }
        if (surfs > 0 && BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)) != 24)
            throw new InvalidDataException("model: no vertex array after the surfaces");
        return res;
    }

    /// The data resources (bulk data) the kept objects use: BodySetups' cooked collision (object-guid flag, bCooked,
    /// then per format an FName and a data resource index), renumbered into a table of their own. Any other kept object
    /// whose data mentions a data resource is not supported (the build stops).
    static (byte[] table, byte[]? ubulk, JsonObject report) BulkUse(LegacyPackage pkg, List<int> kept, Dictionary<int, byte[]> data, Func<int, int> tailOf)
    {
        var src = pkg.DataResources();
        int version = BinaryPrimitives.ReadInt32LittleEndian(src), count = BinaryPrimitives.ReadInt32LittleEndian(src.AsSpan(4));
        var entries = new List<byte[]>();
        var report = new JsonObject { ["before"] = count };
        var users = new SortedDictionary<string, int>();
        foreach (int e in kept)
        {
            if (pkg.ExportClass(e) != "BodySetup") continue;
            var d = data[e];
            int p = tailOf(e) + 4 + 16;                       // object-guid flag, BodySetupGuid
            int cooked = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            if (cooked == 0) continue;
            int formats = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p));
            if (formats == 0) continue;
            // the cooked data's data resource: an index right before its inline payload, the entry's serial offset (from
            // the export's start) being where that payload starts
            int found = -1;
            for (int q = p; q + 4 <= d.Length && q < p + 64; q++)
            {
                int idx = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(q));
                if (idx < 0 || idx >= count) continue;
                var en = src.AsSpan(8 + idx * LegacyPackage.DataResourceSize, LegacyPackage.DataResourceSize);
                long off = BinaryPrimitives.ReadInt64LittleEndian(en.Slice(4)), size = BinaryPrimitives.ReadInt64LittleEndian(en.Slice(20));
                if (off == q + 4 && q + 4 + size <= d.Length) { found = q; break; }
            }
            if (found < 0) throw new NotSupportedException($"{pkg.ExportName(e)}: its cooked collision's data resource not found");
            {
                int idx = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(found));
                var entry = src.AsSpan(8 + idx * LegacyPackage.DataResourceSize, LegacyPackage.DataResourceSize).ToArray();
                if ((BinaryPrimitives.ReadUInt32LittleEndian(entry.AsSpan(40)) & 0x40) == 0) throw new NotSupportedException($"{pkg.ExportName(e)}: bulk data not inline");
                BinaryPrimitives.WriteInt32LittleEndian(d.AsSpan(found), entries.Count);
                entries.Add(entry);
                users["BodySetup"] = users.GetValueOrDefault("BodySetup") + 1;
            }
            if (formats != 1) throw new NotSupportedException($"{pkg.ExportName(e)}: {formats} cooked collision formats");
        }
        report["after"] = entries.Count;
        report["users"] = new JsonObject(users.Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)kv.Value)));
        var table = new byte[8 + entries.Count * LegacyPackage.DataResourceSize];
        BinaryPrimitives.WriteInt32LittleEndian(table, version);
        BinaryPrimitives.WriteInt32LittleEndian(table.AsSpan(4), entries.Count);
        for (int i = 0; i < entries.Count; i++) entries[i].CopyTo(table, 8 + i * LegacyPackage.DataResourceSize);
        return (table, null, report);
    }

    /// The level's native data after its properties.
    sealed class LevelTail
    {
        public List<int> Actors = new();
        public int Model, ScriptActor;
        public List<int> ModelComponents = new();
        int _actorsAt, _urlEnd, _end;

        public static LevelTail Read(byte[] d, int tail)
        {
            var t = new LevelTail();
            if (!Unv.AllZero(d.AsSpan(tail, 4))) throw new InvalidDataException("level: no object-guid flag after its properties");
            int p = tail + 4;
            t._actorsAt = p;
            int n = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            for (int i = 0; i < n; i++) { t.Actors.Add(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p))); p += 4; }
            int urlAt = p;
            for (int s = 0; s < 4; s++) Str(d, ref p);                       // protocol, host, map, portal
            int ops = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            for (int i = 0; i < ops; i++) Str(d, ref p);
            p += 8;                                                           // port, valid
            t._urlEnd = p;
            t.Model = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            int mc = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            for (int i = 0; i < mc; i++) { t.ModelComponents.Add(BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p))); p += 4; }
            t.ScriptActor = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            t._end = p;
            if (!Unv.AllZero(d.AsSpan(p))) throw new InvalidDataException("level: unexpected data after LevelScriptActor");
            return t;
        }

        static void Str(byte[] d, ref int p) { int len = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4 + (len >= 0 ? len : -2 * len); }

        public byte[] With(byte[] d, List<int> actors, int? model = null, List<int>? components = null, int? scriptActor = null)
        {
            using var ms = new MemoryStream();
            var bw = new BinaryWriter(ms);
            bw.Write(d, 0, _actorsAt);
            bw.Write(actors.Count);
            foreach (var a in actors) bw.Write(a);
            int urlAt = _actorsAt + 4 + Actors.Count * 4;
            bw.Write(d, urlAt, _urlEnd - urlAt);
            bw.Write(model ?? Model);
            var mc = components ?? ModelComponents;
            bw.Write(mc.Count);
            foreach (var c in mc) bw.Write(c);
            bw.Write(scriptActor ?? ScriptActor);
            bw.Write(d, _end, d.Length - _end);
            bw.Flush();
            return ms.ToArray();
        }
    }
}

/// The world partition's runtime hash with only the stage's own map section, and its streaming policy without the
/// host's other sections.
internal static class StreamingGrids
{
    /// StreamingGrids as the stage's level has it: every grid as it was, its levels down to one with one layer cell
    /// holding the kept map section (key 0).
    public static (byte[] bytes, JsonObject report) OneCell(LegacyPackage pkg, UnvWalker w, byte[][] data, Func<int, UnvWalked> walk, int cell)
    {
        int hash = Enumerable.Range(0, pkg.ExportCount).Single(e => pkg.ExportClass(e) == "WorldPartitionRuntimeSpatialHash");
        var d = data[hash];
        var slot = walk(hash).Slots.Single(s => s.Name == "StreamingGrids");
        var report = new JsonObject();
        var gridSchema = w.Schema("SpatialHashStreamingGrid");
        var levelSchema = w.Schema("SpatialHashStreamingGridLevel");
        var layerSchema = w.Schema("SpatialHashStreamingGridLayerCell");
        int p = slot.Start;
        int grids = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
        using var ms = new MemoryStream();
        var bw = new BinaryWriter(ms);
        bw.Write(grids);
        bool placed = false;
        for (int g = 0; g < grids; g++)
        {
            int gStart = p;
            w.Refs.Clear();
            var gs = w.Block(d, ref p, gridSchema);
            var gl = gs.Single(s => s.Name == "GridLevels");
            // the grid's levels, each kept (a cell's data names its level: the levels stay where they are); in each, only
            // the layer cell that holds the kept map section, with only that section, and the mapping entries to it
            int q = gl.Start;
            int levels = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(q)); q += 4;
            int cells = 0;
            using var lv = new MemoryStream();
            var lw = new BinaryWriter(lv);
            lw.Write(levels);
            int iLayer = UnvWalker.IndexOf(levelSchema, "LayerCells"), iMap = UnvWalker.IndexOf(levelSchema, "LayerCellsMapping");
            int iCells = UnvWalker.IndexOf(layerSchema, "GridCells");
            for (int l = 0; l < levels; l++)
            {
                w.Refs.Clear();
                var ls = w.Block(d, ref q, levelSchema);
                if (ls.Any(s => s.Name != "LayerCells" && s.Name != "LayerCellsMapping"))
                    throw new InvalidDataException("StreamingGrids: a grid level with other properties");
                var layerSlot = ls.FirstOrDefault(s => s.Name == "LayerCells" && !s.Zero);
                var mapSlot = ls.FirstOrDefault(s => s.Name == "LayerCellsMapping" && !s.Zero);
                int found = -1, layers = 0;
                if (layerSlot is not null)
                {
                    int a = layerSlot.Start;
                    layers = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(a)); a += 4;
                    for (int k = 0; k < layers; k++)
                    {
                        w.Refs.Clear();
                        w.Block(d, ref a, layerSchema);
                        foreach (var rf in w.Refs.Where(x => x.Kind == UnvWalker.K.Obj))
                        {
                            cells++;
                            if (BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(rf.Pos)) == cell + 1) found = k;
                        }
                    }
                }
                var pairs = new List<long>();
                if (mapSlot is not null && found >= 0)
                {
                    int a = mapSlot.Start;
                    if (BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(a)) != 0) throw new InvalidDataException("LayerCellsMapping: removed keys");
                    int np = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(a + 4)); a += 8;
                    for (int k = 0; k < np; k++, a += 12)
                        if (BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(a + 8)) == found) pairs.Add(BinaryPrimitives.ReadInt64LittleEndian(d.AsSpan(a)));
                }
                // FSpatialHashStreamingGridLevel { LayerCells: [ { GridCells: [cell] } ] or [], LayerCellsMapping: { key: 0 } or {} }
                Unv.WriteHeader(lw, new[] { new Unv.Slot(iLayer, false), new Unv.Slot(iMap, false) }.OrderBy(x => x.Index).ToList());
                foreach (int which in new[] { iLayer, iMap }.OrderBy(x => x))
                {
                    if (which == iLayer)
                    {
                        if (found < 0) { lw.Write(0); continue; }
                        lw.Write(1);
                        Unv.WriteHeader(lw, [new Unv.Slot(iCells, false)]);
                        lw.Write(1);
                        lw.Write(cell + 1);
                    }
                    else
                    {
                        lw.Write(0);
                        lw.Write(pairs.Count);
                        foreach (var key in pairs) { lw.Write(key); lw.Write(0); }
                    }
                }
                if (found >= 0) { placed = true; report[$"grid {g} level {l}"] = $"the map section, {pairs.Count} mapping key(s)"; }
            }
            report[$"grid {g}"] = $"{levels} levels, {cells} cells before";
            lw.Flush();
            bw.Write(d, gStart, gl.Start - gStart);
            bw.Write(lv.ToArray());
            bw.Write(d, gl.End, p - gl.End);
        }
        if (p != slot.End) throw new InvalidDataException("StreamingGrids: grids end before the property does");
        if (!placed) throw new InvalidDataException("StreamingGrids: the map section is in no grid level");
        bw.Flush();
        report["now"] = "every level kept; only the stage's map section in them";
        return (ms.ToArray(), report);
    }

    /// The streaming policy: properties that list the host's sections' objects (their remapping) keep only the kept
    /// section's entries; the rest as it was.
    public static JsonObject Policy(LegacyPackage pkg, UnvWalker w, byte[][] data, Func<int, UnvWalked> walk, Action<int, Dictionary<string, byte[]?>> edit, int policy, string cell)
    {
        var r = new JsonObject();
        var slots = walk(policy).Slots;
        var d = data[policy];
        var values = new Dictionary<string, byte[]?>();
        foreach (var s in slots)
        {
            r[s.Name] = $"{s.Type.Type}<{s.Type.InnerType?.Type}{(s.Type.ValueType is null ? "" : ", " + s.Type.ValueType.Type)}> {s.End - s.Start} bytes";
            if (s.Type.Type != "MapProperty" || s.Zero) continue;
            // TMap<FName, FName> (object path -> cell name): only the kept cell's entries
            if (s.Type.InnerType?.Type != "NameProperty" || s.Type.ValueType?.Type != "NameProperty")
            {
                values[s.Name] = null;
                r[s.Name] = r[s.Name]!.GetValue<string>() + " -> left out";
                continue;
            }
            int p = s.Start;
            int removed = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            if (removed != 0) throw new InvalidDataException($"{s.Name}: removed keys");
            int count = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4;
            using var ms = new MemoryStream();
            var bw = new BinaryWriter(ms);
            var pairs = new List<byte[]>();
            for (int i = 0; i < count; i++)
            {
                var pair = d.AsSpan(p, 16).ToArray();
                int vn = BinaryPrimitives.ReadInt32LittleEndian(pair.AsSpan(8)), vnum = BinaryPrimitives.ReadInt32LittleEndian(pair.AsSpan(12));
                if (pkg.NameAt(vn, vnum) == cell) pairs.Add(pair);
                p += 16;
            }
            bw.Write(0); bw.Write(pairs.Count);
            foreach (var x in pairs) bw.Write(x);
            bw.Flush();
            values[s.Name] = pairs.Count == 0 ? null : ms.ToArray();
            r[s.Name] = $"{count} -> {pairs.Count} entries";
        }
        if (values.Count > 0) edit(policy, values);
        return r;
    }
}
