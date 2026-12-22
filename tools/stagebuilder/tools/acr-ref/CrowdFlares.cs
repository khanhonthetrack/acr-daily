using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using CUE4Parse.MappingsProvider;

namespace AcrRef;

/// The crowd's smoke flares in more colours than the game's one (purple), each spectator with a flare one of them.
///
/// How the game picks a flare's effect: a spectator holding a smoke stick gets an animation set of the crowd setup's
/// animation list (DA_CrowdAnimations, key "Smoke" -> DA_SmokeAnimations) - the first key that fits it (its requirements:
/// e.g. "Talking" asks for the attribute Talking); the crowd member settings (DA_CrowdMassEntityConfigBase's
/// AnimSetsParameters) give the key a particle type ("Smoke"); the crowd manager's particles component
/// (BC_CrowdSystemParticles) maps the type to an effect (NS_CrowdSmoke), its variants by condition (night:
/// NS_CrowdFlare_Red) - the first that applies, never mixed (all seen in game, 2026-11-12). The smoke's colour is its
/// material's tint (MI_CrowdNewSmoke's albedo_filter; a colour literal of the effect's scripts, changed, changed nothing).
///
/// So, for the stage only: copies of the material tinted (red, orange, yellow, green, blue, white) and of the effect
/// drawing with each; a copy of the animation list with a key more per colour, first ("SmokeRed" ... -> the same
/// DA_SmokeAnimations, asking for the attribute "FlareRed" ...: GameProps' crowds give the flare holders one each in
/// turn, one in seven none: the game's purple); copies of the member settings giving each key its own particle type;
/// the stage's crowd manager (in its persistent level) pointed at the copies (its setup refs, as the game's with the
/// animation list ours; its entity configs) and its particles component mapping the types to the coloured effects (each
/// with the game's night variant).
internal static class CrowdFlares
{
    public const string Template = "/Game/Data/Crowd/Particles/NS_CrowdSmoke";
    public const string Material = "/Game/Data/Crowd/Particles/MI_CrowdNewSmoke";
    public const string Animations = "/Game/Data/Crowd/DataAssets/DA_CrowdAnimations";
    public const string ConfigBase = "/Game/Data/Crowd/DataAssets/DA_CrowdMassEntityConfigBase";
    public const string Config = "/Game/Data/Crowd/DataAssets/DA_CrowdMassEntityConfig";
    public const string Manager = "/Game/Data/Crowd/Blueprints/BC_CrowdSystemManager_Wales";
    public const string Particles = "/Game/Data/Crowd/Blueprints/BC_CrowdSystemParticles";
    /// the game packages the copies are made from (the build extracts them)
    public static readonly string[] Templates = [Template, Material, Animations, ConfigBase, Config, Manager, Particles];
    const string CameraFlash = "/Game/Data/Crowd/CameraFlash/NS_CrowdCameraFlash";
    const string NightFlare = "/Game/Data/Crowd/Particles/NS_CrowdFlare_Red";
    const string HighResConfig = "/Game/Data/Crowd/DataAssets/DA_HighResCrowdMassEntityConfig";
    const string ParticlesClass = "BC_CrowdSystemParticles_C", ManagerClass = "BC_CrowdSystemManager_Wales_C";
    const string SmokeKey = "Smoke";
    // the material's albedo_filter (linear RGBA)
    static readonly float[] GameFilter = [1f, 0.489582f, 0.489582f, 1f];

    /// The copies' tints (the material's albedo_filter; with 1, 1, 1 the smoke is grey-white, so these as seen, about
    /// as bright as the game's purple, which stays one of them).
    public static readonly (string Name, float[] Rgb)[] Colours =
    [
        ("Red", [1.6f, 0.08f, 0.06f]),
        ("Orange", [1.8f, 0.62f, 0.05f]),          // (1.3, 0.45, 0.04 looked brown in game)
        ("Yellow", [1.5f, 1.2f, 0.06f]),
        ("Green", [0.1f, 0.9f, 0.12f]),
        ("Blue", [0.1f, 0.35f, 1.6f]),
        ("White", [1.1f, 1.1f, 1.1f]),
    ];

    static string Fx(string root, string name) => $"{root.TrimEnd('/')}/Fx/{name}";

    static string LegacyFile(string legacy, string package) =>
        Path.Combine(legacy, "acr", "Content", package["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar) + ".uasset");

    static string Obj(string p) => p[(p.LastIndexOf('/') + 1)..];

    static int I32(byte[] d, int p) => BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p));

    static void Rename(LegacyPackage pkg, string from, string to)
    {
        int i = pkg.FindName(from);
        if (i < 0) throw new InvalidDataException($"{pkg.PackageName}: name {from} not found");
        pkg.RenameName(i, to);
    }

    /// A game package (legacy) as a copy at path: its package name and its object's name changed (and any more names
    /// given: from -> to).
    static LegacyPackage CopyOf(string legacy, string game, string path, params (string from, string to)[] more)
    {
        var pkg = new LegacyPackage(LegacyFile(legacy, game));
        Rename(pkg, Obj(game), Obj(path));
        Rename(pkg, pkg.PackageName, path);
        pkg.SetPackageName(path);
        foreach (var (from, to) in more) Rename(pkg, from, to);
        return pkg;
    }

    static byte[] Floats(float[] v) => v.SelectMany(BitConverter.GetBytes).ToArray();

    static void Replace(byte[] d, byte[] from, byte[] to, string what)
    {
        int at = d.AsSpan().IndexOf(from);
        if (at < 0 || d.AsSpan(at + 1).IndexOf(from) >= 0) throw new InvalidDataException($"{what} not found once");
        to.CopyTo(d, at);
    }

    /// FGuid (four little-endian uint32) from its "A-B-C-D" hex.
    static byte[] Guid(string s) => s.Split('-').SelectMany(x => BitConverter.GetBytes(Convert.ToUInt32(x, 16))).ToArray();

    sealed class Walked(LegacyPackage pkg, UnvWalker w)
    {
        public readonly LegacyPackage Pkg = pkg;
        public readonly UnvWalker W = w;
    }

    static Walked Walk(LegacyPackage pkg, DefaultFileProviderLike provider) =>
        new(pkg, new UnvWalker(provider.Maps, cls => ActorClone.BlueprintSchema(pkg, cls, provider.Provider, provider.Maps))
        { StructName = i => i < 0 ? pkg.ImportName(-i - 1) : i > 0 ? pkg.ExportName(i - 1) : null });

    sealed record DefaultFileProviderLike(CUE4Parse.FileProvider.DefaultFileProvider Provider, TypeMappings Maps);

    /// An export's top-level properties: (data, slots, where its native tail starts, schema).
    static (byte[] d, List<UnvWalker.Slot> slots, int tail, Struct schema) Props(Walked x, int e)
    {
        var d = x.Pkg.GetExportData(e);
        int p = 0;
        x.W.Refs.Clear();
        var schema = x.W.Schema(x.Pkg.ExportClass(e));
        var slots = x.W.Block(d, ref p, schema);
        return (d, slots, p, schema);
    }

    /// The entries of a map property: (key, value start, value end, the value's references).
    static List<(string key, int start, int end, List<UnvWalker.Ref> refs)> Entries(Walked x, byte[] d, int at, PropertyType map)
    {
        if (I32(d, at) != 0) throw new InvalidDataException("a map with keys removed");
        int n = I32(d, at + 4), p = at + 8;
        var res = new List<(string, int, int, List<UnvWalker.Ref>)>();
        for (int k = 0; k < n; k++)
        {
            if (I32(d, p + 4) != 0) throw new InvalidDataException("a map key with a number");
            var key = x.Pkg.NameAt(I32(d, p), 0);
            p += 8;
            int start = p;
            x.W.Refs.Clear();
            x.W.ValueAt(d, ref p, map.ValueType!);
            res.Add((key, start, p, x.W.Refs.ToList()));
        }
        return res;
    }

    /// A map property's value with entries added: each a copy of the entry `like` under a new key, names in it swapped.
    static byte[] MapPlus(Walked x, byte[] d, UnvWalker.Slot slot, string like, IEnumerable<(string key, Dictionary<string, string> swaps)> adds)
    {
        var entries = Entries(x, d, slot.Start, slot.Type);
        var src = entries.Single(e => e.key == like);
        var list = adds.ToList();
        using var ms = new MemoryStream();
        var bw = new BinaryWriter(ms);
        bw.Write(0);
        bw.Write(entries.Count + list.Count);
        bw.Write(d.AsSpan(slot.Start + 8, slot.End - slot.Start - 8));
        foreach (var (key, swaps) in list)
        {
            bw.Write(x.Pkg.AddExportName(key)); bw.Write(0);
            var v = d[src.start..src.end];
            foreach (var r in src.refs.Where(r => r.Kind == UnvWalker.K.Name))
                if (swaps.TryGetValue(x.Pkg.NameAt(I32(d, r.Pos), 0), out var to))
                    BinaryPrimitives.WriteInt32LittleEndian(v.AsSpan(r.Pos - src.start), x.Pkg.AddExportName(to));
            bw.Write(v);
        }
        bw.Flush();
        return ms.ToArray();
    }

    static int CopyImport(LegacyPackage src, int idx, LegacyPackage dst)
    {
        if (idx == 0) return 0;
        if (idx > 0) throw new InvalidDataException($"{src.PackageName}: a reference to its own export {src.ExportName(idx - 1)}");
        var (cp, cn, on) = src.ImportFNames(-idx - 1);
        return dst.FindOrAddImport(cp, cn, CopyImport(src, src.ImportOuter(-idx - 1), dst), on);
    }

    /// A value of type t at start in src's data, for dst: its package indices made dst's imports, its names dst's
    /// (swapped as given).
    static byte[] Transplant(Walked src, byte[] d, int start, PropertyType t, LegacyPackage dst, Dictionary<string, string>? swaps = null)
    {
        src.W.Refs.Clear();
        int p = start;
        src.W.ValueAt(d, ref p, t);
        var b = d[start..p];
        foreach (var r in src.W.Refs)
        {
            int at = r.Pos - start;
            if (r.Kind == UnvWalker.K.Name)
            {
                var s = src.Pkg.NameAt(I32(d, r.Pos), 0);
                if (swaps is not null && swaps.TryGetValue(s, out var to)) s = to;
                BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(at), dst.AddExportName(s));
            }
            else BinaryPrimitives.WriteInt32LittleEndian(b.AsSpan(at), CopyImport(src.Pkg, I32(d, r.Pos), dst));
        }
        return b;
    }

    static string Key(string colour) => SmokeKey + colour;

    /// The attribute a spectator with a flare of this colour carries (GameProps' crowds).
    public static string Marker(string colour) => "Flare" + colour;

    /// A fresh, stable GUID for a copy (from its path: the same build, the same bytes).
    static string NewGuid(string path)
    {
        var h = MD5.HashData(Encoding.UTF8.GetBytes(path));
        return string.Join("-", Enumerable.Range(0, 4).Select(i => BitConverter.ToUInt32(h, i * 4).ToString("X8")));
    }

    /// The copies made (written under outRoot) and the stage's persistent level under outRoot edited in place.
    public static JsonObject Apply(Options o, string legacy, string outRoot, string root)
    {
        var r = new JsonObject();
        var derived = new JsonObject();
        using var provider = Program.Open(o);
        var pv = new DefaultFileProviderLike(provider, provider.MappingsForGame!);
        void Save(LegacyPackage pkg, string path, string game) { pkg.SaveTo(LegacyFile(outRoot, path)); derived[path] = game; }

        // the tinted materials and the effects drawing with them
        var effects = new List<(string colour, string path)>();
        foreach (var (colour, rgb) in Colours)
        {
            var mat = Fx(root, "MI_flare_" + colour.ToLowerInvariant());
            var m = CopyOf(legacy, Material, mat);
            var md = m.GetExportData(0);
            Replace(md, Floats(GameFilter), Floats([rgb[0], rgb[1], rgb[2], 1f]), $"{Material}'s albedo_filter");
            m.SetExportData(0, md);
            Save(m, mat, Material);
            var fx = Fx(root, "NS_flare_" + colour.ToLowerInvariant());
            Save(CopyOf(legacy, Template, fx, (Material, mat), (Obj(Material), Obj(mat))), fx, Template);
            effects.Add((colour, fx));
        }

        // the animation list: a key more per colour, first (the first key that fits is taken), the same animation set as
        // "Smoke", for a spectator with the colour's marker only (the requirement of the game's "Talking" key, its
        // attribute the marker)
        var anims = Fx(root, "DA_flare_CrowdAnimations");
        {
            var x = Walk(CopyOf(legacy, Animations, anims), pv);
            int e = x.Pkg.FindExport(Obj(anims));
            var (d, slots, tail, schema) = Props(x, e);
            var slot = slots.Single(s => s.Name == "AnimationSetsConfigs");
            var entries = Entries(x, d, slot.Start, slot.Type);
            var vSchema = x.W.Schema(slot.Type.ValueType!.StructType);
            (byte[] v, List<UnvWalker.Slot> s) Value(string key)
            {
                var en = entries.Single(t => t.key == key);
                var v = d[en.start..en.end];
                int p = 0;
                x.W.Refs.Clear();
                return (v, x.W.Block(v, ref p, vSchema));
            }
            var (smokeV, smokeS) = Value(SmokeKey);
            var (talkV, talkS) = Value("Talking");
            var req = talkS.Single(t => t.Name == "Requirement");
            x.W.Refs.Clear();
            int rp = req.Start;
            x.W.ValueAt(talkV, ref rp, req.Type);
            var reqRefs = x.W.Refs.Where(t => t.Kind == UnvWalker.K.Name).ToList();
            if (reqRefs.Count(t => x.Pkg.NameAt(I32(talkV, t.Pos), 0) == "Talking") != 1)
                throw new InvalidDataException($"{Animations}: the Talking key's requirement not as expected");
            using var ms = new MemoryStream();
            var bw = new BinaryWriter(ms);
            bw.Write(0);
            bw.Write(entries.Count + Colours.Length);
            foreach (var (colour, _) in Colours)
            {
                var r_ = talkV[req.Start..req.End];
                foreach (var t in reqRefs)
                    if (x.Pkg.NameAt(I32(talkV, t.Pos), 0) == "Talking")
                        BinaryPrimitives.WriteInt32LittleEndian(r_.AsSpan(t.Pos - req.Start), x.Pkg.AddExportName(Marker(colour)));
                bw.Write(x.Pkg.AddExportName(Key(colour))); bw.Write(0);
                bw.Write(ActorClone.With(smokeV, smokeS, smokeV.Length, vSchema, new() { ["Requirement"] = r_ }));
            }
            bw.Write(d.AsSpan(slot.Start + 8, slot.End - slot.Start - 8));
            bw.Flush();
            x.Pkg.SetExportData(e, ActorClone.With(d, slots, tail, schema, new() { ["AnimationSetsConfigs"] = ms.ToArray() }));
            Save(x.Pkg, anims, Animations);
        }

        // the member settings: each new key its own particle type; a GUID of their own (the game's configs are cached
        // by theirs)
        var cfgBase = Fx(root, "DA_flare_CrowdMassEntityConfigBase");
        {
            var x = Walk(CopyOf(legacy, ConfigBase, cfgBase), pv);
            int e = x.Pkg.FindExport("CrowdSystemMemberConfigTrait_0");
            var (d, slots, tail, schema) = Props(x, e);
            var cp = slots.Single(s => s.Name == "ConfigParameters");
            var sub = d[cp.Start..cp.End];
            int sp = 0;
            x.W.Refs.Clear();
            var subSchema = x.W.Schema(cp.Type.StructType);
            var subSlots = x.W.Block(sub, ref sp, subSchema);
            var asp = subSlots.Single(s => s.Name == "AnimSetsParameters");
            var map = MapPlus(x, sub, asp, SmokeKey,
                Colours.Select(c => (Key(c.Name), new Dictionary<string, string> { [SmokeKey] = Key(c.Name) })));
            var newSub = ActorClone.With(sub, subSlots, sub.Length, subSchema, new() { ["AnimSetsParameters"] = map });
            x.Pkg.SetExportData(e, ActorClone.With(d, slots, tail, schema, new() { ["ConfigParameters"] = newSub }));
            int a = x.Pkg.FindExport(Obj(cfgBase));
            var ad = x.Pkg.GetExportData(a);
            Replace(ad, Guid("CFA9D2F1-46118321-4BB85EBB-B5299891"), Guid(NewGuid(cfgBase)), $"{ConfigBase}'s ConfigGuid");
            x.Pkg.SetExportData(a, ad);
            Save(x.Pkg, cfgBase, ConfigBase);
        }
        var cfg = Fx(root, "DA_flare_CrowdMassEntityConfig");
        {
            var pkg = CopyOf(legacy, Config, cfg, (ConfigBase, cfgBase), (Obj(ConfigBase), Obj(cfgBase)));
            int a = pkg.FindExport(Obj(cfg));
            var ad = pkg.GetExportData(a);
            Replace(ad, Guid("98553BD4-478C6253-8BB73998-BF4849D3"), Guid(NewGuid(cfg)), $"{Config}'s ConfigGuid");
            pkg.SetExportData(a, ad);
            Save(pkg, cfg, Config);
        }
        r["derived"] = derived;

        // the stage's persistent level
        var levelPath = HostPaths.Resolve(outRoot, Scenery.Persistent);
        var lvl = Walk(new LegacyPackage(levelPath), pv);
        var L = lvl.Pkg;
        int Only(string cls)
        {
            var hits = Enumerable.Range(0, L.ExportCount).Where(e => L.ExportClass(e) == cls).ToList();
            if (hits.Count != 1) throw new InvalidDataException($"the level has {hits.Count} {cls}, not 1");
            return hits[0];
        }
        int Imp(string path, string clsPkg, string cls)
        {
            int pk = L.FindOrAddImport(("/Script/CoreUObject", 0), ("Package", 0), 0, (path, 0));
            return L.FindOrAddImport((clsPkg, 0), (cls, 0), pk, (Obj(path), 0));
        }
        void AddCbs(int e, IEnumerable<int> more)
        {
            var deps = L.ExportDeps(e);
            int[] D(string kind) => deps.Where(x => x.kind == kind).Select(x => x.index).ToArray();
            L.SetExportDeps(e, D("SBS"), D("CBS").Concat(more).Distinct().ToArray(), D("SBC"), D("CBC"));
        }
        void Set(int e, string prop, byte[] value)
        {
            var (d, slots, tail, schema) = Props(lvl, e);
            L.SetExportData(e, ActorClone.With(d, slots, tail, schema, new() { [prop] = value }));
        }
        void Name(BinaryWriter bw, string s) { bw.Write(L.AddExportName(s)); bw.Write(0); }

        int manager = Only(ManagerClass);
        // its setup refs: the game's (the manager blueprint's), the animation list ours
        {
            var src = Walk(new LegacyPackage(LegacyFile(legacy, Manager)), pv);
            int sp = Enumerable.Range(0, src.Pkg.ExportCount).Single(e => src.Pkg.ExportName(e) == "SetupProvider"
                && src.Pkg.ExportName(src.Pkg.ExportOuter(e) - 1).StartsWith("Default__"));
            var (d, slots, _, _) = Props(src, sp);
            var refs = slots.Single(s => s.Name == "SetupRefs");
            var v = Transplant(src, d, refs.Start, refs.Type, L, new() { [Animations] = anims, [Obj(Animations)] = Obj(anims) });
            var (md, mslots, _, _) = Props(lvl, manager);
            int provider_ = I32(md, mslots.Single(s => s.Name == "SetupProvider").Start) - 1;
            if (L.ExportClass(provider_) != "CrowdSystemSetupProvider") throw new InvalidDataException("the manager's SetupProvider is not its own");
            Set(provider_, "SetupRefs", v);
        }
        // its entity configs: the member settings ours, the high-res crowd's the game's
        {
            int ours = Imp(cfg, "/Script/MassSpawner", "MassEntityConfigAsset"), hi = Imp(HighResConfig, "/Script/MassSpawner", "MassEntityConfigAsset");
            using var ms = new MemoryStream();
            var bw = new BinaryWriter(ms);
            bw.Write(0); bw.Write(2);
            Name(bw, "CrowdSetup"); bw.Write(ours);
            Name(bw, "HighResCrowdSetup"); bw.Write(hi);
            bw.Flush();
            Set(manager, "EntityConfigs", ms.ToArray());
            AddCbs(manager, [ours, hi]);
        }
        // its particles: each smoke type an effect, with the game's night variant (the particles blueprint's)
        {
            int comp = Only(ParticlesClass);
            var src = Walk(new LegacyPackage(LegacyFile(legacy, Particles)), pv);
            int cdo = Enumerable.Range(0, src.Pkg.ExportCount).Single(e => src.Pkg.ExportName(e) == "Default__" + ParticlesClass);
            var (d, slots, _, _) = Props(src, cdo);
            var pt = slots.Single(s => s.Name == "ParticlesTypes");
            var smoke = Entries(src, d, pt.Start, pt.Type).Single(e => e.key == SmokeKey);
            int sp = smoke.start;
            src.W.Refs.Clear();
            var vslots = src.W.Block(d, ref sp, src.W.Schema(pt.Type.ValueType!.StructType));
            var vs = vslots.Single(s => s.Name == "Variants");
            var night = Transplant(src, d, vs.Start, vs.Type, L);
            int flash = Imp(CameraFlash, "/Script/Niagara", "NiagaraSystem");
            var types = new List<(string key, int system)> { (SmokeKey, Imp(Template, "/Script/Niagara", "NiagaraSystem")) };
            types.AddRange(effects.Select(fx => (Key(fx.colour), Imp(fx.path, "/Script/Niagara", "NiagaraSystem"))));
            // ParticlesTypes: Map<Name, CrowdSystemParticlesTypeConfig { 0 ParticleSystem, 1 Variants }>
            using var ms = new MemoryStream();
            var bw = new BinaryWriter(ms);
            bw.Write(0); bw.Write(types.Count + 1);
            foreach (var (key, system) in types)
            {
                Name(bw, key);
                Unv.WriteHeader(bw, [new(0, false), new(1, false)]);
                bw.Write(system);
                bw.Write(night);
            }
            Name(bw, "CameraFlash");
            Unv.WriteHeader(bw, [new(0, false)]);
            bw.Write(flash);
            bw.Flush();
            Set(comp, "ParticlesTypes", ms.ToArray());
            AddCbs(comp, types.Select(t => t.system).Append(flash).Append(Imp(NightFlare, "/Script/Niagara", "NiagaraSystem")));
        }
        L.SaveTo(levelPath);
        r["smoke"] = $"{SmokeKey} (the game's purple) and {string.Join(", ", Colours.Select(c => Key(c.Name)))}: a spectator with a flare " +
                     "the colour of the marker it carries (GameProps' crowds; none: purple), the crowd setup's animation list, member " +
                     "settings and particles the stage's own copies";
        return r;
    }

    /// crowd-flares --legacy <dir with the game's Templates> --out <stage-build out dir> --root <package root>: Apply on
    /// an already built stage (a try by hand).
    public static int Cli(Options o)
    {
        var r = Apply(o, o.Named["legacy"], o.Out!, o.Named["root"]);
        Console.WriteLine(r.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }
}
