namespace AcrRef;

/// Export data that may outgrow one .NET array (2 GiB): a stream over a list of chunks, written by appending and
/// read back with long positions. LegacyPackage keeps exports this large out of byte[] (see SetExportData,
/// OpenExportData, SaveTo); everything smaller stays a plain array as before.
internal sealed class BigBuffer : Stream
{
    const int ChunkSize = 1 << 28;                   // 256 MiB
    readonly List<byte[]> _chunks = new();
    long _length, _pos;

    public override bool CanRead => true;
    public override bool CanSeek => true;
    public override bool CanWrite => true;
    public override long Length => _length;
    public override long Position { get => _pos; set => _pos = value >= 0 ? value : throw new ArgumentOutOfRangeException(nameof(value)); }
    public override void Flush() { }

    public override long Seek(long offset, SeekOrigin origin) => Position = origin switch
    {
        SeekOrigin.Begin => offset, SeekOrigin.Current => _pos + offset, _ => _length + offset,
    };

    public override void SetLength(long value)
    {
        Reserve(value);
        _length = value;
        if (_pos > value) _pos = value;
    }

    void Reserve(long size)
    {
        while ((long)_chunks.Count * ChunkSize < size) _chunks.Add(new byte[ChunkSize]);
    }

    public override int Read(byte[] buffer, int offset, int count) => Read(buffer.AsSpan(offset, count));

    public override int Read(Span<byte> dst)
    {
        int done = 0;
        while (done < dst.Length && _pos < _length)
        {
            int c = (int)(_pos / ChunkSize), at = (int)(_pos % ChunkSize);
            int n = (int)Math.Min(Math.Min(dst.Length - done, ChunkSize - at), _length - _pos);
            _chunks[c].AsSpan(at, n).CopyTo(dst[done..]);
            done += n;
            _pos += n;
        }
        return done;
    }

    public override void Write(byte[] buffer, int offset, int count) => Write(buffer.AsSpan(offset, count));

    public override void Write(ReadOnlySpan<byte> src)
    {
        Reserve(_pos + src.Length);
        int done = 0;
        while (done < src.Length)
        {
            int c = (int)(_pos / ChunkSize), at = (int)(_pos % ChunkSize);
            int n = Math.Min(src.Length - done, ChunkSize - at);
            src.Slice(done, n).CopyTo(_chunks[c].AsSpan(at));
            done += n;
            _pos += n;
        }
        if (_pos > _length) _length = _pos;
    }

    public override void WriteByte(byte value) => Write([value]);

    /// The whole content to dst (from the start, whatever the position).
    public void WriteTo(Stream dst)
    {
        long left = _length;
        foreach (var c in _chunks)
        {
            if (left <= 0) break;
            int n = (int)Math.Min(left, ChunkSize);
            dst.Write(c, 0, n);
            left -= n;
        }
    }

    /// As one array, when it fits in one.
    public byte[] ToArray()
    {
        if (_length > Array.MaxLength) throw new InvalidOperationException($"{_length} bytes do not fit in one array");
        var a = new byte[_length];
        using var ms = new MemoryStream(a);
        WriteTo(ms);
        return a;
    }
}

/// A read-only window [offset, offset + length) of a file.
internal sealed class FileRegion : Stream
{
    readonly FileStream _f;
    readonly long _start, _length;
    long _pos;

    public FileRegion(string path, long offset, long length)
    {
        _f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20);
        _start = offset;
        _length = length;
    }

    public override bool CanRead => true;
    public override bool CanSeek => true;
    public override bool CanWrite => false;
    public override long Length => _length;
    public override long Position { get => _pos; set => _pos = value; }
    public override void Flush() { }
    public override long Seek(long offset, SeekOrigin origin) => _pos = origin switch
    {
        SeekOrigin.Begin => offset, SeekOrigin.Current => _pos + offset, _ => _length + offset,
    };
    public override void SetLength(long value) => throw new NotSupportedException();
    public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();

    public override int Read(byte[] buffer, int offset, int count)
    {
        int n = (int)Math.Min(count, _length - _pos);
        if (n <= 0) return 0;
        _f.Position = _start + _pos;
        n = _f.Read(buffer, offset, n);
        _pos += n;
        return n;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) _f.Dispose();
        base.Dispose(disposing);
    }
}
