using System.Buffers.Binary;
using System.Text;

namespace AcrRef;

/// A cooked legacy package (.uasset + .uexp) as written by `retoc to-legacy` for UE 5.6 (unversioned,
/// FilterEditorOnly). Supports appending names and imports and replacing export data; everything else in
/// the header is copied verbatim and only its offsets are shifted.
///
/// Header order (retoc legacy_asset.rs): summary, name map, import map (32 B each), export map (96 B each),
/// then cell maps / depends / asset registry / preload dependencies / data resources up to TotalHeaderSize.
internal sealed class LegacyPackage
{
    const int ImportSize = 32, ExportSize = 96;

    readonly byte[] _header;
    readonly int _namesOffset, _namesEnd, _importsOffset, _exportsOffset, _exportsEnd, _totalHeaderSize;
    readonly int _origNameCount, _origImportCount;
    readonly Dictionary<string, int> _fieldPos = new();
    readonly List<int> _shiftablePos = new(), _generationsPos = new();
    readonly List<string> _names = new();
    readonly List<int> _nameHashes = new();
    readonly List<byte[]> _imports = new();
    readonly List<byte[]> _exports = new();
    readonly List<byte[]> _exportData = new();
    // exports too large for one array (a stage's visuals over 2 GiB): where they are in the .uexp read, or the buffer
    // they were built in; their _exportData entry is empty
    readonly Dictionary<int, (long length, string? file, long offset, BigBuffer? buffer)> _big = new();
    readonly byte[] _uexpTag;
    // exports added (AddExport): appended after the original ones, with their preload dependencies appended to the
    // header's table and an empty entry each in the depends map
    int _origExportCount = -1;
    readonly List<int> _newDeps = new();

    public string PackageName { get; }
    public IReadOnlyList<string> Names => _names;
    public int ExportCount => _exports.Count;
    public int ImportCount => _imports.Count;

    public LegacyPackage(string uassetPath)
    {
        _header = File.ReadAllBytes(uassetPath);
        var uexpPath = Path.ChangeExtension(uassetPath, ".uexp");
        using var uexp = new FileStream(uexpPath, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20);
        var d = _header;
        int p = 0;
        int I32() { int v = BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(p)); p += 4; return v; }
        string FStr()
        {
            int len = I32();
            if (len == 0) return "";
            string s = len > 0 ? Encoding.Latin1.GetString(d, p, len - 1) : Encoding.Unicode.GetString(d, p, -len * 2 - 2);
            p += len > 0 ? len : -len * 2;
            return s;
        }
        void Field(string name) { _fieldPos[name] = p; p += 4; }

        if (BinaryPrimitives.ReadUInt32LittleEndian(d) != 0x9E2A83C1) throw new InvalidDataException("not a package");
        p = 4;
        int legacy = I32();
        if (legacy != -9) throw new NotSupportedException($"legacy file version {legacy}, expected -9 (UE 5.6)");
        p += 4 * 4;                                   // UE3, UE4, UE5, licensee versions
        p += 20;                                      // saved hash
        Field("TotalHeaderSize");
        int customVersions = I32(); p += customVersions * 20;
        _packageNamePos = p;
        PackageName = FStr();
        _packageNameEnd = p;
        uint flags = BinaryPrimitives.ReadUInt32LittleEndian(d.AsSpan(p)); p += 4;
        if ((flags & 0x80000000) == 0) throw new NotSupportedException("package is not FilterEditorOnly");
        Field("NameCount"); Field("NameOffset");
        Field("SoftObjectPathsCount"); Field("SoftObjectPathsOffset");
        p += 8;                                       // gatherable text data count/offset
        Field("ExportCount"); Field("ExportOffset");
        Field("ImportCount"); Field("ImportOffset");
        Field("CellExportCount"); Field("CellExportOffset");
        Field("CellImportCount"); Field("CellImportOffset");
        Field("MetaDataOffset"); Field("DependsOffset");
        Field("SoftPackageReferencesCount"); Field("SoftPackageReferencesOffset");
        Field("SearchableNamesOffset"); Field("ThumbnailTableOffset");
        int generations = I32();
        for (int g = 0; g < generations; g++) { _generationsPos.Add(p); p += 8; }
        for (int e = 0; e < 2; e++) { p += 2 + 2 + 2 + 4; FStr(); }   // saved-by / compatible-with engine versions
        p += 4 + 4 + 4;                               // compression flags, compressed chunk count, package source
        int additional = I32(); for (int a = 0; a < additional; a++) FStr();
        Field("AssetRegistryDataOffset");
        _fieldPos["BulkDataStartOffset"] = p; p += 8;
        Field("WorldTileInfoDataOffset");
        int chunkIds = I32(); p += chunkIds * 4;
        Field("PreloadDependencyCount"); Field("PreloadDependencyOffset");
        Field("NamesReferencedFromExportDataCount");
        _fieldPos["PayloadTocOffset"] = p; p += 8;
        Field("DataResourceOffset");

        int Get(string f) => BinaryPrimitives.ReadInt32LittleEndian(d.AsSpan(_fieldPos[f]));
        _namesOffset = Get("NameOffset");
        if (p != _namesOffset) throw new InvalidDataException($"summary parse ended at {p}, name map starts at {_namesOffset}");
        _totalHeaderSize = Get("TotalHeaderSize");

        _origNameCount = Get("NameCount");
        for (int n = 0; n < _origNameCount; n++) { _names.Add(FStr()); _nameHashes.Add(I32()); }
        _namesEnd = p;
        _importsOffset = Get("ImportOffset");
        _origImportCount = Get("ImportCount");
        if (_importsOffset != _namesEnd || Get("SoftObjectPathsOffset") != _namesEnd)
            throw new InvalidDataException("import map does not directly follow the name map");
        for (int i = 0; i < _origImportCount; i++) _imports.Add(d.AsSpan(_importsOffset + i * ImportSize, ImportSize).ToArray());
        _exportsOffset = Get("ExportOffset");
        if (_exportsOffset != _importsOffset + _origImportCount * ImportSize) throw new InvalidDataException("export map does not follow the import map");
        int exportCount = Get("ExportCount");
        for (int e = 0; e < exportCount; e++) _exports.Add(d.AsSpan(_exportsOffset + e * ExportSize, ExportSize).ToArray());
        _exportsEnd = _exportsOffset + exportCount * ExportSize;

        foreach (var f in new[] { "CellExportOffset", "CellImportOffset", "MetaDataOffset", "DependsOffset", "SoftPackageReferencesOffset",
                                  "SearchableNamesOffset", "ThumbnailTableOffset", "AssetRegistryDataOffset",
                                  "WorldTileInfoDataOffset", "PreloadDependencyOffset", "DataResourceOffset" })
            _shiftablePos.Add(_fieldPos[f]);

        long dataTotal = 0;
        for (int e = 0; e < exportCount; e++)
        {
            long off = SerialOffset(e) - _totalHeaderSize, size = SerialSize(e);
            if (size > Array.MaxLength)
            {
                _big[e] = (size, uexpPath, off, null);       // read on demand (OpenExportData, SaveTo)
                _exportData.Add([]);
            }
            else
            {
                var a = new byte[size];
                uexp.Position = off;
                uexp.ReadExactly(a);
                _exportData.Add(a);
            }
            dataTotal += size;
        }
        if (dataTotal + 4 != uexp.Length) throw new InvalidDataException($"exports cover {dataTotal} of {uexp.Length - 4} uexp bytes");
        _uexpTag = new byte[4];
        uexp.Position = uexp.Length - 4;
        uexp.ReadExactly(_uexpTag);
        for (int e = 1; e < exportCount; e++)
            if (SerialOffset(e) < SerialOffset(e - 1)) throw new NotSupportedException("exports are not stored in export-map order");
    }

    long SerialSize(int e) => BinaryPrimitives.ReadInt64LittleEndian(_exports[e].AsSpan(28));
    long SerialOffset(int e) => BinaryPrimitives.ReadInt64LittleEndian(_exports[e].AsSpan(36));

    public string NameAt(int index, int number) => number == 0 ? _names[index] : $"{_names[index]}_{number - 1}";
    string FNameAt(byte[] entry, int at) => NameAt(BinaryPrimitives.ReadInt32LittleEndian(entry.AsSpan(at)), BinaryPrimitives.ReadInt32LittleEndian(entry.AsSpan(at + 4)));

    public string ExportName(int e) => FNameAt(_exports[e], 16);
    public int ExportOuter(int e) => BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(12));
    public string ExportClass(int e)
    {
        int c = BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(0));
        return c < 0 ? ImportName(-c - 1) : c > 0 ? ExportName(c - 1) : "";
    }
    public void SetExportOuter(int e, int outer) => BinaryPrimitives.WriteInt32LittleEndian(_exports[e].AsSpan(12), outer);
    public uint ExportFlags(int e) => BinaryPrimitives.ReadUInt32LittleEndian(_exports[e].AsSpan(24));
    public void SetExportFlags(int e, uint flags) => BinaryPrimitives.WriteUInt32LittleEndian(_exports[e].AsSpan(24), flags);

    /// Preload dependencies of an export: (kind, header position, package index). Kinds in the order of the export map's
    /// counts: SerializationBeforeSerialization, CreateBeforeSerialization, SerializationBeforeCreate, CreateBeforeCreate.
    public List<(string kind, int pos, int index)> ExportDeps(int e)
    {
        int first = BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(76));
        var res = new List<(string, int, int)>();
        if (first < 0) return res;
        int origDeps = BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["PreloadDependencyCount"]));
        if (first >= origDeps)
        {
            // an added export's: in _newDeps (no header position: SetDep cannot change them)
            int i = first - origDeps;
            string[] ks = ["SBS", "CBS", "SBC", "CBC"];
            for (int k = 0; k < 4; k++)
                for (int n = BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(80 + k * 4)); n > 0; n--) res.Add((ks[k], -1, _newDeps[i++]));
            return res;
        }
        int at = BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["PreloadDependencyOffset"])) + first * 4;
        string[] kinds = ["SBS", "CBS", "SBC", "CBC"];
        for (int k = 0; k < 4; k++)
            for (int n = BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(80 + k * 4)); n > 0; n--, at += 4)
                res.Add((kinds[k], at, BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(at))));
        return res;
    }

    /// Rewrites one preload dependency in place (positions come from ExportDeps; the region is copied verbatim on save).
    public void SetDep(int pos, int index)
    {
        if (pos < _exportsEnd || pos + 4 > _totalHeaderSize) throw new ArgumentOutOfRangeException(nameof(pos));
        BinaryPrimitives.WriteInt32LittleEndian(_header.AsSpan(pos), index);
    }

    public string ImportName(int i) => FNameAt(_imports[i], 20);
    public string ImportClassName(int i) => FNameAt(_imports[i], 8);
    public string ImportClassPackage(int i) => FNameAt(_imports[i], 0);
    public int ImportOuter(int i) => BinaryPrimitives.ReadInt32LittleEndian(_imports[i].AsSpan(16));
    public byte[] ImportEntry(int i) => _imports[i];

    public int FindName(string s) => _names.IndexOf(s);
    public int FindExport(string name, string? cls = null, Func<int, bool>? pred = null)
    {
        var hits = Enumerable.Range(0, _exports.Count)
            .Where(e => ExportName(e) == name && (cls is null || ExportClass(e) == cls) && (pred is null || pred(e))).ToList();
        if (hits.Count != 1) throw new InvalidOperationException($"export {name} ({cls}) matched {hits.Count} times");
        return hits[0];
    }

    /// Offset of the header region after the export map (cell maps, depends, preload dependencies, data resources).
    public int HeaderTailStart => _exportsEnd;
    public int HeaderField(string name) => BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos[name]));
    public IEnumerable<string> HeaderFieldNames => _fieldPos.Keys;

    public byte[] GetExportData(int e) => _big.TryGetValue(e, out var b)
        ? throw new InvalidOperationException($"export {e} ({ExportName(e)}) is {b.length} bytes, more than one array holds: use OpenExportData")
        : _exportData[e];
    public void SetExportData(int e, byte[] data) { _exportData[e] = data; _big.Remove(e); }

    /// An export's data built in a BigBuffer: kept as an array when it fits in one, else as the buffer.
    public void SetExportData(int e, BigBuffer data)
    {
        if (data.Length <= Array.MaxLength) { SetExportData(e, data.ToArray()); return; }
        _exportData[e] = [];
        _big[e] = (data.Length, null, 0, data);
    }

    public long ExportDataLength(int e) => _big.TryGetValue(e, out var b) ? b.length : _exportData[e].Length;
    public bool IsLargeExport(int e) => _big.ContainsKey(e);

    /// Any export's data as a read-only stream (large ones from their file or buffer, without loading them).
    public Stream OpenExportData(int e)
    {
        if (!_big.TryGetValue(e, out var b)) return new MemoryStream(_exportData[e], writable: false);
        if (b.buffer is not null) { b.buffer.Position = 0; return new NonClosing(b.buffer); }
        return new FileRegion(b.file!, b.offset, b.length);
    }

    sealed class NonClosing(Stream s) : Stream
    {
        public override bool CanRead => s.CanRead; public override bool CanSeek => s.CanSeek; public override bool CanWrite => false;
        public override long Length => s.Length; public override long Position { get => s.Position; set => s.Position = value; }
        public override void Flush() { }
        public override int Read(byte[] buffer, int offset, int count) => s.Read(buffer, offset, count);
        public override long Seek(long offset, SeekOrigin origin) => s.Seek(offset, origin);
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }

    public int AddName(string s)
    {
        int i = _names.IndexOf(s);
        if (i >= 0) return i;
        _names.Add(s);
        _nameHashes.Add(0);
        return _names.Count - 1;
    }

    int? _exportNameCount;

    /// A name referenced from export data. IoStore keeps only the first NamesReferencedFromExportDataCount names for
    /// export data (the rest are header-only), so new ones are inserted at the end of that range and the header-only
    /// names after it move up by one (their references in the import and export maps are remapped); names added with
    /// AddName after the range would be dropped by `retoc to-zen`.
    public int AddExportName(string s)
    {
        _exportNameCount ??= BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["NamesReferencedFromExportDataCount"]));
        int n = _exportNameCount.Value;
        int i = _names.IndexOf(s);
        if (i >= 0 && i < n) return i;
        if (BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["SoftObjectPathsCount"])) != 0)
            throw new NotSupportedException("packages with soft object paths in the header are not supported");
        if (i >= 0)
        {
            // a header-only name (imports, export names) moved to the end of the export-data range: the names between
            // move up by one, and the import and export maps follow
            int h = _nameHashes[i];
            _names.RemoveAt(i); _nameHashes.RemoveAt(i);
            _names.Insert(n, s); _nameHashes.Insert(n, h);
            void Move(byte[] entry, int at)
            {
                int v = BinaryPrimitives.ReadInt32LittleEndian(entry.AsSpan(at));
                int nv = v == i ? n : v >= n && v < i ? v + 1 : v;
                if (nv != v) BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(at), nv);
            }
            foreach (var imp in _imports) { Move(imp, 0); Move(imp, 8); Move(imp, 20); }
            foreach (var exp in _exports) Move(exp, 16);
            _exportNameCount = n + 1;
            return n;
        }
        _names.Insert(n, s);
        _nameHashes.Insert(n, 0);
        void Shift(byte[] entry, int at)
        {
            int v = BinaryPrimitives.ReadInt32LittleEndian(entry.AsSpan(at));
            if (v >= n) BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(at), v + 1);
        }
        foreach (var imp in _imports) { Shift(imp, 0); Shift(imp, 8); Shift(imp, 20); }
        foreach (var exp in _exports) Shift(exp, 16);
        _exportNameCount = n + 1;
        return n;
    }

    /// Appends an export (returns its FPackageIndex, positive): class, template and outer as package indices, its name
    /// (an export-data name: AddExportName), object flags, its serialized data, and its preload dependencies by kind
    /// (SerializationBeforeSerialization, CreateBeforeSerialization, SerializationBeforeCreate, CreateBeforeCreate).
    public int AddExport(int classIndex, int templateIndex, int outerIndex, string name, uint flags, byte[] data,
                         int[] sbs, int[] cbs, int[] sbc, int[] cbc, int nameNumber = 0)
    {
        if (_origExportCount < 0) _origExportCount = _exports.Count;
        var e = new byte[ExportSize];
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(0), classIndex);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(8), templateIndex);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(12), outerIndex);
        int n = AddExportName(name);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(16), n);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(20), nameNumber);
        BinaryPrimitives.WriteUInt32LittleEndian(e.AsSpan(24), flags);
        int preloadCount = BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["PreloadDependencyCount"]));
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(76), preloadCount + _newDeps.Count);   // FirstExportDependency
        int k = 0;
        foreach (var list in new[] { sbs, cbs, sbc, cbc })
        {
            BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(80 + 4 * k++), list.Length);
            _newDeps.AddRange(list);
        }
        _exports.Add(e);
        _exportData.Add(data);
        return _exports.Count;
    }

    /// Replaces an export's preload dependencies: the new lists go to the end of the table (as an added export's), the
    /// old entries stay unused.
    public void SetExportDeps(int e, int[] sbs, int[] cbs, int[] sbc, int[] cbc)
    {
        if (_origExportCount < 0) _origExportCount = _exports.Count;
        int preloadCount = BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(_fieldPos["PreloadDependencyCount"]));
        BinaryPrimitives.WriteInt32LittleEndian(_exports[e].AsSpan(76), preloadCount + _newDeps.Count);
        int k = 0;
        foreach (var list in new[] { sbs, cbs, sbc, cbc })
        {
            BinaryPrimitives.WriteInt32LittleEndian(_exports[e].AsSpan(80 + 4 * k++), list.Length);
            _newDeps.AddRange(list);
        }
    }

    public int ExportClassIndex(int e) => BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(0));
    public int ExportSuperIndex(int e) => BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(4));

    /// One export of a rebuilt package: class, super, template and outer as the new package's indices, the source export
    /// (its export-map entry's other fields are kept), its new data and preload dependencies (new indices).
    public sealed record RebuiltExport(int Class, int Super, int Template, int Outer, int Source, byte[] Data, int[] Sbs, int[] Cbs, int[] Sbc, int[] Cbc);

    /// Writes a package made from this one: the same summary and names; these imports (this package's import numbers, in
    /// their new order; each one's outer through mapImport: old import number -> new package index); these exports; an
    /// empty depends entry each; the asset registry data as it was; the preload dependencies; this data resource table
    /// (and .ubulk, or none). Nothing of the old export map, depends map or preload table is kept.
    public void WriteRebuilt(string uassetPath, IReadOnlyList<RebuiltExport> exports, IReadOnlyList<int> imports, byte[] dataResources, byte[]? ubulk,
                             Func<int, int> mapImport)
    {
        using var nameBytes = new MemoryStream();
        var nw = new BinaryWriter(nameBytes);
        for (int i = 0; i < _names.Count; i++)
        {
            var s = _names[i];
            if (s.All(c => c < 128)) { nw.Write(s.Length + 1); nw.Write(Encoding.ASCII.GetBytes(s)); nw.Write((byte)0); }
            else { nw.Write(-(s.Length + 1)); nw.Write(Encoding.Unicode.GetBytes(s)); nw.Write((short)0); }
            nw.Write(_nameHashes[i]);
        }
        nw.Flush();
        int arAt = HeaderField("AssetRegistryDataOffset"), preAt = HeaderField("PreloadDependencyOffset"), depAt = HeaderField("DependsOffset");
        if (!(depAt == _exportsEnd && arAt == depAt + _exports.Count * 4 && preAt > arAt))
            throw new NotSupportedException("header tables not in the order depends, asset registry, preload dependencies");
        var assetRegistry = _header.AsSpan(arAt, preAt - arAt).ToArray();

        int importsAt = _namesOffset + (int)nameBytes.Length;
        int exportsAt = importsAt + imports.Count * ImportSize;
        int exportsEnd = exportsAt + exports.Count * ExportSize;
        int arNew = exportsEnd + exports.Count * 4;
        int preNew = arNew + assetRegistry.Length;
        int preCount = exports.Sum(x => x.Sbs.Length + x.Cbs.Length + x.Sbc.Length + x.Cbc.Length);
        int drNew = preNew + preCount * 4;
        int total = drNew + dataResources.Length;

        var h = new byte[total];
        _header.AsSpan(0, _namesOffset).CopyTo(h);
        nameBytes.ToArray().CopyTo(h, _namesOffset);
        int p = importsAt;
        foreach (int i in imports)
        {
            var entry = (byte[])_imports[i].Clone();
            int outer = BinaryPrimitives.ReadInt32LittleEndian(entry.AsSpan(16));
            if (outer > 0) throw new InvalidDataException($"import {ImportName(i)} inside an export");
            if (outer < 0) BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(16), mapImport(-outer - 1));
            entry.CopyTo(h, p); p += ImportSize;
        }
        long offset = total;
        int dep = 0;
        var pre = new List<int>();
        foreach (var x in exports)
        {
            var entry = (byte[])_exports[x.Source].Clone();
            BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(0), x.Class);
            BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(4), x.Super);
            BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(8), x.Template);
            BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(12), x.Outer);
            BinaryPrimitives.WriteInt64LittleEndian(entry.AsSpan(28), x.Data.Length);
            BinaryPrimitives.WriteInt64LittleEndian(entry.AsSpan(36), offset);
            offset += x.Data.Length;
            int nd = x.Sbs.Length + x.Cbs.Length + x.Sbc.Length + x.Cbc.Length;
            BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(76), nd == 0 ? -1 : dep);
            int k = 0;
            foreach (var list in new[] { x.Sbs, x.Cbs, x.Sbc, x.Cbc })
            {
                BinaryPrimitives.WriteInt32LittleEndian(entry.AsSpan(80 + 4 * k++), list.Length);
                pre.AddRange(list);
            }
            dep += nd;
            entry.CopyTo(h, p); p += ExportSize;
        }
        // depends map: an empty array each (zeros, as the array is already)
        assetRegistry.CopyTo(h, arNew);
        for (int i = 0; i < pre.Count; i++) BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(preNew + i * 4), pre[i]);
        dataResources.CopyTo(h, drNew);

        void Set32(string f, int v) => BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(_fieldPos[f]), v);
        Set32("TotalHeaderSize", total);
        Set32("NameCount", _names.Count);
        if (_exportNameCount is { } enc) Set32("NamesReferencedFromExportDataCount", enc);
        Set32("SoftObjectPathsOffset", importsAt);
        Set32("ImportCount", imports.Count); Set32("ImportOffset", importsAt);
        Set32("ExportCount", exports.Count); Set32("ExportOffset", exportsAt);
        Set32("CellExportOffset", exportsEnd); Set32("CellImportOffset", exportsEnd);
        Set32("DependsOffset", exportsEnd);
        Set32("AssetRegistryDataOffset", arNew);
        Set32("PreloadDependencyCount", pre.Count); Set32("PreloadDependencyOffset", preNew);
        Set32("DataResourceOffset", drNew);
        foreach (var f in new[] { "MetaDataOffset", "SoftPackageReferencesOffset", "SearchableNamesOffset", "ThumbnailTableOffset", "WorldTileInfoDataOffset" })
            if (HeaderField(f) != 0) throw new NotSupportedException($"{f} is set");
        foreach (var g in _generationsPos)
        {
            BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(g), exports.Count);
            BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(g + 4), _names.Count);
        }
        BinaryPrimitives.WriteInt64LittleEndian(h.AsSpan(_fieldPos["BulkDataStartOffset"]), offset);

        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(uassetPath))!);
        var uexpPath = Path.ChangeExtension(uassetPath, ".uexp");
        using (var u = new FileStream(uexpPath + ".tmp", FileMode.Create, FileAccess.Write, FileShare.None, 1 << 22))
        {
            foreach (var x in exports) u.Write(x.Data);
            u.Write(_uexpTag);
        }
        File.Move(uexpPath + ".tmp", uexpPath, overwrite: true);
        File.WriteAllBytes(uassetPath, h);
        var ubulkPath = Path.ChangeExtension(uassetPath, ".ubulk");
        if (ubulk is not null) File.WriteAllBytes(ubulkPath, ubulk);
        else if (File.Exists(ubulkPath)) File.Delete(ubulkPath);
    }
    public int ExportTemplateIndex(int e) => BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(8));
    public (string name, int number) ExportFName(int e) => (_names[BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(16))],
                                                           BinaryPrimitives.ReadInt32LittleEndian(_exports[e].AsSpan(20)));

    /// An import entry's names as (name-map string, number): class package, class name, object name.
    public ((string, int) cp, (string, int) cn, (string, int) on) ImportFNames(int i)
    {
        var x = _imports[i];
        (string, int) F(int at) => (_names[BinaryPrimitives.ReadInt32LittleEndian(x.AsSpan(at))], BinaryPrimitives.ReadInt32LittleEndian(x.AsSpan(at + 4)));
        return (F(0), F(8), F(20));
    }

    /// The import with exactly these names (strings and numbers) and outer, added when missing (the entry's last four
    /// bytes, bImportOptional, from `optional`).
    public int FindOrAddImport((string, int) cp, (string, int) cn, int outerIndex, (string, int) on, int optional = 0)
    {
        for (int i = 0; i < _imports.Count; i++)
        {
            var (a, b, c) = ImportFNames(i);
            if (a == cp && b == cn && c == on && ImportOuter(i) == outerIndex) return -i - 1;
        }
        var e = new byte[ImportSize];
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(0), AddName(cp.Item1)); BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(4), cp.Item2);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(8), AddName(cn.Item1)); BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(12), cn.Item2);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(16), outerIndex);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(20), AddName(on.Item1)); BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(24), on.Item2);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(28), optional);
        _imports.Add(e);
        return -_imports.Count;
    }

    /// Appends an import and returns its FPackageIndex (negative).
    public int AddImport(string classPackage, string className, int outerIndex, string objectName)
    {
        var e = new byte[ImportSize];
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(0), AddName(classPackage));
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(8), AddName(className));
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(16), outerIndex);
        BinaryPrimitives.WriteInt32LittleEndian(e.AsSpan(20), AddName(objectName));
        _imports.Add(e);
        return -_imports.Count;
    }

    public (byte[] uasset, byte[] uexp) Save()
    {
        if (_big.Count > 0) throw new InvalidOperationException($"{PackageName} has exports over 2 GiB: use SaveTo");
        var h = Header();
        using var u = new MemoryStream();
        WriteUexp(u);
        return (h, u.ToArray());
    }

    /// The export data and the uexp tag, in export-map order (large exports streamed from their file or buffer).
    void WriteUexp(Stream u)
    {
        for (int e = 0; e < _exportData.Count; e++)
        {
            if (!_big.TryGetValue(e, out var b)) { u.Write(_exportData[e]); continue; }
            if (b.buffer is not null) { b.buffer.WriteTo(u); continue; }
            using var src = new FileRegion(b.file!, b.offset, b.length);
            src.CopyTo(u, 1 << 22);
        }
        u.Write(_uexpTag);
    }

    byte[] Header()
    {
        using var nameBytes = new MemoryStream();
        for (int n = 0; n < _names.Count; n++)
        {
            var s = _names[n];
            bool ascii = s.All(c => c < 128);
            var bw = new BinaryWriter(nameBytes);
            if (ascii) { bw.Write(s.Length + 1); bw.Write(Encoding.ASCII.GetBytes(s)); bw.Write((byte)0); }
            else { bw.Write(-(s.Length + 1)); bw.Write(Encoding.Unicode.GetBytes(s)); bw.Write((short)0); }
            bw.Write(_nameHashes[n]); // new names: 0 (unused by the game, retoc writes 0)
        }
        int delta1 = (int)nameBytes.Length - (_namesEnd - _namesOffset);
        int delta2 = (_imports.Count - _origImportCount) * ImportSize;
        int added = _origExportCount < 0 ? 0 : _exports.Count - _origExportCount;
        int delta3 = added * ExportSize;
        int delta = delta1 + delta2 + delta3;

        // the header after the export map, with the added exports' entries: an empty one each at the end of the depends
        // map (one TArray<FPackageIndex> per export) and their preload dependencies at the end of that table
        var tail = _header.AsSpan(_exportsEnd, _totalHeaderSize - _exportsEnd).ToArray();
        int dependsEnd = -1, preloadEnd = -1;
        bool grew = added > 0 || _newDeps.Count > 0;
        if (grew)
        {
            int depOff = HeaderField("DependsOffset"), preOff = HeaderField("PreloadDependencyOffset"), preCount = HeaderField("PreloadDependencyCount");
            if (depOff < _exportsEnd || preOff < _exportsEnd) throw new NotSupportedException("no depends map / preload table after the export map");
            dependsEnd = depOff + _origExportCount * 4;
            preloadEnd = preOff + preCount * 4;
            if (preloadEnd < dependsEnd) throw new NotSupportedException("the preload table comes before the depends map");
            var depIns = new byte[added * 4];
            var preIns = new byte[_newDeps.Count * 4];
            for (int i = 0; i < _newDeps.Count; i++) BinaryPrimitives.WriteInt32LittleEndian(preIns.AsSpan(i * 4), _newDeps[i]);
            tail = tail.AsSpan(0, dependsEnd - _exportsEnd).ToArray().Concat(depIns)
                .Concat(tail.AsSpan(dependsEnd - _exportsEnd, preloadEnd - dependsEnd).ToArray()).Concat(preIns)
                .Concat(tail.AsSpan(preloadEnd - _exportsEnd).ToArray()).ToArray();
        }
        int grow = tail.Length - (_totalHeaderSize - _exportsEnd);
        int newTotal = _totalHeaderSize + delta + grow;

        var h = new byte[newTotal];
        _header.AsSpan(0, _namesOffset).CopyTo(h);
        nameBytes.ToArray().CopyTo(h, _namesOffset);
        int p = _namesEnd + delta1;
        foreach (var imp in _imports) { imp.CopyTo(h, p); p += ImportSize; }
        int exportsAt = p;
        long offset = newTotal, end = newTotal;
        for (int e = 0; e < _exports.Count; e++)
        {
            var entry = (byte[])_exports[e].Clone();
            BinaryPrimitives.WriteInt64LittleEndian(entry.AsSpan(28), ExportDataLength(e));
            BinaryPrimitives.WriteInt64LittleEndian(entry.AsSpan(36), offset);
            offset += ExportDataLength(e);
            end = offset;
            entry.CopyTo(h, p); p += ExportSize;
        }
        tail.CopyTo(h.AsSpan(p));

        void Set32(string f, int v) => BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(_fieldPos[f]), v);
        Set32("TotalHeaderSize", newTotal);
        Set32("NameCount", _names.Count);
        if (_exportNameCount is { } enc) Set32("NamesReferencedFromExportDataCount", enc);
        Set32("SoftObjectPathsOffset", _namesEnd + delta1);
        Set32("ImportCount", _imports.Count);
        Set32("ImportOffset", _namesEnd + delta1);
        Set32("ExportOffset", exportsAt);
        if (grew)
        {
            Set32("ExportCount", _exports.Count);
            Set32("PreloadDependencyCount", HeaderField("PreloadDependencyCount") + _newDeps.Count);
        }
        foreach (var pos in _shiftablePos)
        {
            int v = BinaryPrimitives.ReadInt32LittleEndian(h.AsSpan(pos));
            if (v <= 0 || v < _exportsOffset) continue;
            int nv = v + delta;
            if (grew)
            {
                if (v >= dependsEnd) nv += added * 4;                  // (tables after the depends map's new entries)
                if (v >= preloadEnd) nv += _newDeps.Count * 4;         // (and after the preload table's new ones)
            }
            BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(pos), nv);
        }
        foreach (var g in _generationsPos)
        {
            BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(g + 4), _names.Count);
            if (added > 0) BinaryPrimitives.WriteInt32LittleEndian(h.AsSpan(g), _exports.Count);
        }
        BinaryPrimitives.WriteInt64LittleEndian(h.AsSpan(_fieldPos["BulkDataStartOffset"]), end);
        if (_dataResources is not null) h = SpliceDataResources(h);
        if (_newPackageName is not null) h = SplicePackageName(h);

        using var u = new MemoryStream();
        return h;
    }

    string? _newPackageName;
    byte[]? _dataResources;
    int _packageNamePos, _packageNameEnd;

    /// Renames a name-map entry in place (all references keep their index).
    public void RenameName(int index, string s) { _names[index] = s; _nameHashes[index] = 0; }

    /// Changes the package name in the summary (the name-map entry is renamed separately with RenameName).
    public void SetPackageName(string name) => _newPackageName = name;

    /// The data resource table (bulk data metadata, UE 5.2+): int32 version, int32 count, 44-byte entries
    /// (flags u32, serial offset i64, duplicate serial offset i64, serial size i64, raw size i64, outer index i32,
    /// legacy bulk data flags u32). Inline payloads have serial offsets relative to the export data.
    public const int DataResourceSize = 44;
    public byte[] DataResources()
    {
        int at = HeaderField("DataResourceOffset");
        if (at <= 0) return [];
        int n = BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(at + 4));
        return _header.AsSpan(at, 8 + n * DataResourceSize).ToArray();
    }
    public void SetDataResources(byte[] table) => _dataResources = table;

    byte[] SpliceDataResources(byte[] h)
    {
        int oldAt = HeaderField("DataResourceOffset");
        if (oldAt <= 0) throw new NotSupportedException("package has no data resource table");
        if (BinaryPrimitives.ReadInt64LittleEndian(_header.AsSpan(_fieldPos["PayloadTocOffset"])) > 0)
            throw new NotSupportedException("package has a payload TOC; resizing the data resources is not supported");
        foreach (var pos in _shiftablePos)
            if (BinaryPrimitives.ReadInt32LittleEndian(_header.AsSpan(pos)) > oldAt)
                throw new NotSupportedException("a header table follows the data resources; resizing them is not supported");
        int at = BinaryPrimitives.ReadInt32LittleEndian(h.AsSpan(_fieldPos["DataResourceOffset"]));
        int oldLen = DataResources().Length;
        var r = h.AsSpan(0, at).ToArray().Concat(_dataResources!).Concat(h.AsSpan(at + oldLen).ToArray()).ToArray();
        int d = r.Length - h.Length;
        BinaryPrimitives.WriteInt32LittleEndian(r.AsSpan(_fieldPos["TotalHeaderSize"]), BinaryPrimitives.ReadInt32LittleEndian(r.AsSpan(_fieldPos["TotalHeaderSize"])) + d);
        ShiftExportData(r, d, BinaryPrimitives.ReadInt32LittleEndian(r.AsSpan(_fieldPos["ExportOffset"])), 0);
        return r;
    }

    byte[] SplicePackageName(byte[] h)
    {
        var s = _newPackageName!;
        var fstr = new byte[4 + s.Length + 1];
        BinaryPrimitives.WriteInt32LittleEndian(fstr, s.Length + 1);
        Encoding.ASCII.GetBytes(s).CopyTo(fstr, 4);
        var r = h.AsSpan(0, _packageNamePos).ToArray().Concat(fstr).Concat(h.AsSpan(_packageNameEnd).ToArray()).ToArray();
        int d = fstr.Length - (_packageNameEnd - _packageNamePos);
        int P(string f) => _fieldPos[f] >= _packageNameEnd ? _fieldPos[f] + d : _fieldPos[f];
        void Add(string f) { int v = BinaryPrimitives.ReadInt32LittleEndian(r.AsSpan(P(f))); if (v > 0) BinaryPrimitives.WriteInt32LittleEndian(r.AsSpan(P(f)), v + d); }
        Add("TotalHeaderSize");
        foreach (var f in new[] { "NameOffset", "SoftObjectPathsOffset", "ExportOffset", "ImportOffset" }) Add(f);
        foreach (var f in _fieldPos.Where(kv => _shiftablePos.Contains(kv.Value)).Select(kv => kv.Key)) Add(f);
        var toc = r.AsSpan(P("PayloadTocOffset"));
        if (BinaryPrimitives.ReadInt64LittleEndian(toc) > 0) BinaryPrimitives.WriteInt64LittleEndian(toc, BinaryPrimitives.ReadInt64LittleEndian(toc) + d);
        ShiftExportData(r, d, BinaryPrimitives.ReadInt32LittleEndian(r.AsSpan(P("ExportOffset"))), d);
        return r;
    }

    /// Moves the export data (serial offsets and BulkDataStartOffset) by d bytes; fieldShift: how far the summary
    /// fields after the package name moved.
    void ShiftExportData(byte[] r, int d, int exportsAt, int fieldShift)
    {
        for (int e = 0; e < _exports.Count; e++)
        {
            var s = r.AsSpan(exportsAt + e * ExportSize + 36);
            BinaryPrimitives.WriteInt64LittleEndian(s, BinaryPrimitives.ReadInt64LittleEndian(s) + d);
        }
        var b = r.AsSpan(_fieldPos["BulkDataStartOffset"] + fieldShift);
        BinaryPrimitives.WriteInt64LittleEndian(b, BinaryPrimitives.ReadInt64LittleEndian(b) + d);
    }

    /// Writes the package; the .uexp is streamed (any size), through a temporary file, since a large export may still be
    /// read from the file being replaced. editHeader: a last change to the header bytes (relocate's package name).
    public void SaveTo(string uassetPath, Func<byte[], byte[]>? editHeader = null)
    {
        var h = Header();
        if (editHeader is not null) h = editHeader(h);
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(uassetPath))!);
        var uexpPath = Path.ChangeExtension(uassetPath, ".uexp");
        var tmp = uexpPath + ".tmp";
        using (var u = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 22))
            WriteUexp(u);
        File.Move(tmp, uexpPath, overwrite: true);
        File.WriteAllBytes(uassetPath, h);
        long at = 0;                                   // large exports read from a file: now from the one just written
        for (int e = 0; e < _exportData.Count; e++)
        {
            if (_big.TryGetValue(e, out var b) && b.buffer is null) _big[e] = (b.length, uexpPath, at, null);
            at += ExportDataLength(e);
        }
    }
}
