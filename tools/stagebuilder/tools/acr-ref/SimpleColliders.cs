namespace AcrRef;

/// BakedSimpleCollisionData: TArray&lt;FSimpleColliderAggregatedData { Boxes, Spheres, Capsules, PhysMaterial, Owner }&gt;
/// with FKBoxElem / FKSphereElem / FKSphylElem (UE units, cm, Z up).
internal static class SimpleColliders
{
    public sealed class Info
    {
        public int Entries, Boxes, Spheres, Capsules;
        public List<int> CenterAt = new();   // byte offset of each shape's FVector Center
        public List<(int At, int End)> Owners = new();   // FSoftObjectPath Owner bytes of each entry
        public int End;
    }

    public static Info Parse(byte[] d, int start, int boolSize = 1)
    {
        var info = new Info();
        int p = start;
        int n = BitConverter.ToInt32(d, p); p += 4;
        for (int i = 0; i < n; i++)
        {
            info.Entries++;
            foreach (var s in Unv.ReadHeader(d, ref p))
            {
                if (s.Zero) continue;
                switch (s.Index)
                {
                    case 0: info.Boxes += Shapes(d, ref p, info, [24, 24, 4, 4, 4, 4, 8, boolSize, 1]); break;
                    case 1: info.Spheres += Shapes(d, ref p, info, [24, 4, 4, 8, boolSize, 1]); break;
                    case 2: info.Capsules += Shapes(d, ref p, info, [24, 24, 4, 4, 4, 8, boolSize, 1]); break;
                    case 3: p += 4; break;
                    case 4:
                        int ownerAt = p;
                        p += 16;
                        int len = BitConverter.ToInt32(d, p); p += 4;
                        p += len >= 0 ? len : -len * 2;
                        info.Owners.Add((ownerAt, p));
                        break;
                    default: throw new InvalidDataException($"simple collider property {s.Index}");
                }
            }
        }
        info.End = p;
        return info;
    }

    /// Parks the first `entries` entries' shapes (the host's) where nothing can touch them, in place: each at its own spot
    /// (spot(k) for the k-th shape: UE cm; a grid under the stage, never two in one place: shapes stacked at one point hang the
    /// stage load), no rotation, one ordinary size for all (boxes 50 cm, spheres r 50 cm, capsules r 30 cm x 1 m: 1 cm shapes hung
    /// the load too, the physics sizing its grid by the smallest). Their owners, names and flags stay (bookkeeping); their place
    /// and size (the host's layout) do not. -> shapes changed
    public static int Neutralize(byte[] d, int start, int entries, int boolSize, Func<int, (double X, double Y, double Z)> spot)
    {
        int p = start, changed = 0;
        int n = BitConverter.ToInt32(d, p); p += 4;
        for (int i = 0; i < n; i++)
        {
            bool host = i < entries;
            foreach (var s in Unv.ReadHeader(d, ref p))
            {
                if (s.Zero) continue;
                switch (s.Index)
                {
                    case 0: changed += Park(d, ref p, host, [24, 24, 4, 4, 4, 4, 8, boolSize, 1], [(2, 50f), (3, 50f), (4, 50f)], spot, changed); break;   // boxes: X, Y, Z
                    case 1: changed += Park(d, ref p, host, [24, 4, 4, 8, boolSize, 1], [(1, 50f)], spot, changed); break;                              // spheres: Radius
                    case 2: changed += Park(d, ref p, host, [24, 24, 4, 4, 4, 8, boolSize, 1], [(2, 30f), (3, 100f)], spot, changed); break;            // capsules: Radius, Length
                    case 3: p += 4; break;
                    case 4:
                        p += 16;
                        int len = BitConverter.ToInt32(d, p); p += 4;
                        p += len >= 0 ? len : -len * 2;
                        break;
                    default: throw new InvalidDataException($"simple collider property {s.Index}");
                }
            }
        }
        return changed;
    }

    static int Park(byte[] d, ref int p, bool host, int[] sizes, (int Slot, float Cm)[] sizeSlots, Func<int, (double X, double Y, double Z)> spot, int before)
    {
        int n = BitConverter.ToInt32(d, p); p += 4;
        for (int i = 0; i < n; i++)
            foreach (var s in Unv.ReadHeader(d, ref p))
            {
                if (s.Zero) continue;
                if (s.Index >= sizes.Length) throw new InvalidDataException($"shape property {s.Index}");
                if (host)
                {
                    if (s.Index == 0)
                    {
                        var (x, y, z) = spot(before + i);
                        BitConverter.GetBytes(x).CopyTo(d, p); BitConverter.GetBytes(y).CopyTo(d, p + 8); BitConverter.GetBytes(z).CopyTo(d, p + 16);
                    }
                    else if (s.Index == 1 && sizes[1] == 24) Array.Clear(d, p, 24);                     // rotation
                    else if (sizeSlots.FirstOrDefault(z => z.Slot == s.Index) is { Slot: > 0 } sz) BitConverter.GetBytes(sz.Cm).CopyTo(d, p);
                }
                p += sizes[s.Index];
            }
        return host ? n : 0;
    }

    /// Shape arrays: slot 0 is always the FVector Center; sizes[] gives each slot's value size.
    static int Shapes(byte[] d, ref int p, Info info, int[] sizes)
    {
        int n = BitConverter.ToInt32(d, p); p += 4;
        for (int i = 0; i < n; i++)
            foreach (var s in Unv.ReadHeader(d, ref p))
            {
                if (s.Zero) continue;
                if (s.Index >= sizes.Length) throw new InvalidDataException($"shape property {s.Index}");
                if (s.Index == 0) info.CenterAt.Add(p);
                p += sizes[s.Index];
            }
        return n;
    }

    /// Human-readable dump of entries [from, from+count) for convention checks.
    public static void Dump(byte[] d, int start, int from, int count, Func<int, string> importName, TextWriter w)
    {
        int p = start;
        int n = BitConverter.ToInt32(d, p); p += 4;
        string[][] names =
        [
            ["Center", "Rotation", "X", "Y", "Z", "RestOffset", "Name", "bContributeToMass", "CollisionEnabled"],
            ["Center", "Radius", "RestOffset", "Name", "bContributeToMass", "CollisionEnabled"],
            ["Center", "Rotation", "Radius", "Length", "RestOffset", "Name", "bContributeToMass", "CollisionEnabled"],
        ];
        string[] kinds = ["box", "sphere", "capsule"];
        for (int i = 0; i < n; i++)
        {
            bool show = i >= from && i < from + count;
            var sb = new System.Text.StringBuilder();
            foreach (var s in Unv.ReadHeader(d, ref p))
            {
                if (s.Zero) { if (show) sb.Append($" [{s.Index}=zero]"); continue; }
                switch (s.Index)
                {
                    case <= 2:
                        int m = BitConverter.ToInt32(d, p); p += 4;
                        for (int k = 0; k < m; k++)
                        {
                            sb.Append($"\n    {kinds[s.Index]}:");
                            foreach (var e in Unv.ReadHeader(d, ref p))
                            {
                                var nm = names[s.Index][e.Index];
                                if (e.Zero) { sb.Append($" {nm}=0"); continue; }
                                switch (nm)
                                {
                                    case "Center" or "Rotation":
                                        sb.Append($" {nm}=({BitConverter.ToDouble(d, p):0.###}, {BitConverter.ToDouble(d, p + 8):0.###}, {BitConverter.ToDouble(d, p + 16):0.###})"); p += 24; break;
                                    case "Name": sb.Append($" Name=#{BitConverter.ToInt32(d, p)}/{BitConverter.ToInt32(d, p + 4)}"); p += 8; break;
                                    case "bContributeToMass": sb.Append($" {nm}={d[p]}"); p += 1; break;
                                    case "CollisionEnabled": sb.Append($" {nm}={d[p]}"); p += 1; break;
                                    default: sb.Append($" {nm}={BitConverter.ToSingle(d, p):0.###}"); p += 4; break;
                                }
                            }
                        }
                        break;
                    case 3: sb.Append($" PhysMaterial={importName(BitConverter.ToInt32(d, p))}"); p += 4; break;
                    case 4:
                        sb.Append($" Owner=#{BitConverter.ToInt32(d, p)}/{BitConverter.ToInt32(d, p + 8)}");
                        p += 16;
                        int len = BitConverter.ToInt32(d, p); p += 4;
                        if (len > 0) sb.Append($" '{System.Text.Encoding.ASCII.GetString(d, p, len - 1)}'");
                        p += len >= 0 ? len : -len * 2;
                        break;
                }
            }
            if (show) w.WriteLine($"  simple[{i}]{sb}");
        }
    }

    /// Parses with 1-byte bools, falling back to bools carried only by the zero mask.
    public static Info ParseExact(byte[] d, int start, int expectedEnd)
    {
        foreach (var boolSize in new[] { 1, 0 })
        {
            try
            {
                var info = Parse(d, start, boolSize);
                if (info.End == expectedEnd) return info;
            }
            catch (Exception e) when (e is InvalidDataException or ArgumentOutOfRangeException or IndexOutOfRangeException) { }
        }
        throw new InvalidDataException("could not parse BakedSimpleCollisionData to the expected end");
    }
}
