// The two upstream source files are unmodified. These test doubles supply
// only the synthetic v2 table layout used here, with exact array counts.
global using static CUE4Parse.UE4.Versions.EGame;
using System.Buffers.Binary;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Shaders;
using CUE4Parse.UE4.Versions;

namespace Newtonsoft.Json
{
    public sealed class JsonConverterAttribute : Attribute { public JsonConverterAttribute(Type _) {} }
}
namespace CUE4Parse.UE4.Versions
{
    // Only ordering matters. Synthetic selects the 20-byte hash layout.
    public enum EGame { GAME_UE5_0, Synthetic, GAME_UE5_8, GAME_ArenaBreakoutMobile, GAME_MarvelRivals }
}
namespace CUE4Parse.UE4.Shaders
{
    public class FRHIShaderLibrary {}
    public sealed class FShaderCodeArchiveConverter {}
    public sealed class FSerializedShaderArchiveConverter {}
    public sealed class FIoStoreShaderCodeArchive : FRHIShaderLibrary
    {
        public FIoStoreShaderCodeArchive(FArchive _) => throw new InvalidDataException("Unexpected layout");
    }
}
namespace CUE4Parse.UE4.Objects.Core.Misc
{
    public readonly struct FSHAHash
    {
        public readonly byte[] Bytes;
        public FSHAHash(FArchive ar, int size = 20)
        {
            if (size != 20) throw new InvalidDataException("Hash width");
            Bytes = ar.ReadBytes(size);
        }
    }
}
namespace CUE4Parse.UE4.Readers
{
    public sealed class FArchive(byte[] data, int expected, int[] counts = null)
    {
        int table;
        public EGame Game => EGame.Synthetic;
        public int Position { get; set; }

        ReadOnlySpan<byte> Take(int n)
        {
            if (n < 1 || n > 1048576 || Position < 0 || Position > data.Length - n)
                throw new InvalidDataException("Invalid or truncated field");
            var value = data.AsSpan(Position, n);
            Position += n;
            return value;
        }

        public T Read<T>() where T : unmanaged => MemoryMarshal.Read<T>(Take(Unsafe.SizeOf<T>()));
        public byte[] ReadBytes(int n) => Take(n).ToArray();
        public T[] ReadArray<T>() where T : unmanaged => ReadArray<T>(Read<T>);

        public T[] ReadArray<T>(Func<T> next)
        {
            if (counts != null && table >= counts.Length) throw new InvalidDataException("Extra table");
            int n = counts == null ? expected : counts[table++];
            if (Read<int>() != n) throw new InvalidDataException("Unexpected table count");
            var result = new T[n];
            for (int i = 0; i < n; ++i) result[i] = next();
            return result;
        }
    }
}

static class UCheck
{
    static void Check(bool valid, string reason)
    {
        if (!valid) throw new InvalidDataException(reason);
    }

    static string Decode(byte[] data, int n)
    {
        Check(data.Length >= 28 && BinaryPrimitives.ReadUInt32LittleEndian(data) == 2, "Expected v2");
        var reader = new FArchive(data, n);
        var file = new FShaderCodeArchive(reader);
        Check(reader.Position == data.Length && file.ShaderCode.Length == n, "Length or trailing bytes");
        var lib = (FSerializedShaderArchive)file.SerializedShaders;
        var maps = new HashSet<string>();
        var ids = new HashSet<string>();
        var seen = new HashSet<uint>();
        var preloads = new HashSet<uint>();
        var indices = new HashSet<uint>();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        ulong offset = 0;
        for (int i = 0; i < n; i++)
        {
            var id = lib.ShaderHashes[i].Bytes;
            var mapId = lib.ShaderMapHashes[i].Bytes;
            Check(id.Any(b => b != 0) && ids.Add(Convert.ToHexString(id)) &&
                  mapId.Any(b => b != 0) && maps.Add(Convert.ToHexString(mapId)), "Invalid or repeated ID");
            var entry = lib.ShaderEntries[i];
            var code = file.ShaderCode[i];
            Check(entry.Size == code.Length && entry.UncompressedSize == entry.Size &&
                  entry.Offset == offset, "Shader extent");
            offset += entry.Size;
            digest.AppendData(id);
            digest.AppendData(new byte[] { entry.Frequency });
            digest.AppendData(SHA256.HashData(code));

            var map = lib.ShaderMapEntries[i];
            Check(map.NumShaders == 1 && map.NumPreloadEntries == 1 &&
                  map.ShaderIndicesOffset < n && indices.Add(map.ShaderIndicesOffset) &&
                  map.FirstPreloadIndex < n && preloads.Add(map.FirstPreloadIndex), "Map extent");
            uint index = lib.ShaderIndices[map.ShaderIndicesOffset];
            Check(index < n && seen.Add(index), "Shader index");
            var target = lib.ShaderEntries[index];
            var preload = lib.PreloadEntries[map.FirstPreloadIndex];
            Check(preload.Offset >= 0 && (ulong)preload.Offset == target.Offset &&
                  preload.Size == target.Size, "Preload extent");
        }
        Check(28UL + 93UL * (ulong)n + offset == (ulong)data.Length, "Table and payload length");
        return Convert.ToHexString(digest.GetHashAndReset()).ToLowerInvariant();
    }

    static void Reject(byte[] input, int count)
    {
        try { Decode(input, count); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Malformed input accepted");
    }

    // X uses our uncompressed synthetic v2 subset only. Every reference has
    // its own preload entry. Multiple maps may refer to the same shader.
    static string DecodeMaps(byte[] data, int n, int m, int r)
    {
        int head = 28 + 36*m + 37*n + 20*r;
        Check(data.Length > head && BinaryPrimitives.ReadUInt32LittleEndian(data) == 2, "Expected X v2");
        var reader = new FArchive(data, n, new[] { m, n, m, n, r, r });
        var file = new FShaderCodeArchive(reader);
        var lib = (FSerializedShaderArchive)file.SerializedShaders;
        Check(reader.Position == data.Length && file.ShaderCode.Length == n, "X length");
        var ids = new HashSet<string>();
        var values = new byte[n][];
        ulong offset = 0;
        for (int i = 0; i < n; i++)
        {
            var id = lib.ShaderHashes[i].Bytes;
            var entry = lib.ShaderEntries[i];
            var code = file.ShaderCode[i];
            Check(id.Any(b => b != 0) && ids.Add(Convert.ToHexString(id)), "X shader ID");
            Check(entry.Offset == offset && entry.Size == code.Length &&
                  entry.UncompressedSize == entry.Size, "X shader extent");
            offset += entry.Size;
            values[i] = SHA256.HashData(code);
        }
        Check(offset + (ulong)head == (ulong)data.Length, "X payload");
        var maps = new HashSet<string>();
        var covered = new HashSet<uint>();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        uint cursor = 0;
        byte[] count = new byte[4];
        for (int i = 0; i < m; i++)
        {
            var key = lib.ShaderMapHashes[i].Bytes;
            Check(key.Any(b => b != 0) && maps.Add(Convert.ToHexString(key)), "X map ID");
            var map = lib.ShaderMapEntries[i];
            Check(map.ShaderIndicesOffset == cursor && map.FirstPreloadIndex == cursor &&
                  map.NumShaders > 0 && map.NumShaders <= (uint)r - cursor &&
                  map.NumPreloadEntries == map.NumShaders, "X map extent");
            digest.AppendData(key);
            BinaryPrimitives.WriteUInt32LittleEndian(count, map.NumShaders);
            digest.AppendData(count);
            var local = new HashSet<uint>();
            for (uint j = 0; j < map.NumShaders; j++, cursor++)
            {
                uint index = lib.ShaderIndices[cursor];
                Check(index < n && local.Add(index), "X reference");
                covered.Add(index);
                var entry = lib.ShaderEntries[index];
                var preload = lib.PreloadEntries[cursor];
                Check(preload.Offset >= 0 && (ulong)preload.Offset == entry.Offset &&
                      preload.Size == entry.Size, "X preload");
                digest.AppendData(lib.ShaderHashes[index].Bytes);
                digest.AppendData(new byte[] { entry.Frequency });
                digest.AppendData(values[index]);
            }
        }
        Check(cursor == r && covered.Count == n, "X incomplete coverage");
        return Convert.ToHexString(digest.GetHashAndReset()).ToLowerInvariant();
    }

    static void CrossCheckMaps(byte[] input, int n, int m, int r, string expected)
    {
        Check(m >= 1 && m <= 256 && r >= n && r <= 4096, "X fixture counts");
        var actual = DecodeMaps(input, n, m, r);
        Check(actual == expected, "X independent map digest");
        void RejectMap(byte[] bytes)
        {
            try { DecodeMaps(bytes, n, m, r); }
            catch (InvalidDataException) { return; }
            throw new InvalidDataException("X malformed map accepted");
        }
        RejectMap(input[..^1]);
        // First map count, first span, first preload offset, first index.
        foreach (int at in new[] { 4, 16 + 20*(m+n), 24 + 36*m + 37*n, 28 + 36*m + 37*n + 16*r })
        {
            var bad = (byte[])input.Clone();
            BinaryPrimitives.WriteUInt32LittleEndian(bad.AsSpan(at), uint.MaxValue);
            RejectMap(bad);
        }
        Console.WriteLine($"X CUE PASS shaders={n} maps={m} refs={r} digest={actual} negative=5");
    }

    static void Main(string[] args)
    {
        Check(BitConverter.IsLittleEndian && Unsafe.SizeOf<FShaderMapEntry>() == 16 &&
              Unsafe.SizeOf<FShaderCodeEntry>() == 17 && Unsafe.SizeOf<FFileCachePreloadEntry>() == 16,
              "Unsupported struct layout");
        int n = int.Parse(args[0], System.Globalization.CultureInfo.InvariantCulture);
        Check(n >= 1 && n <= 256, "Fixture count");
        bool maps = args.Length == 5 && args[2] == "maps";
        Check(maps || args.Length == 2, "Fixture arguments");
        var path = Path.Combine(Directory.GetParent(Environment.CurrentDirectory).FullName,
                                maps ? "x-fixture.bin" : "u-fixture.bin");
        var f = new FileInfo(path);
        Check(f.Length > 28 && f.Length <= 16 * 1024 * 1024 &&
              (f.Attributes & FileAttributes.ReparsePoint) == 0, "Fixture file");
        byte[] input = File.ReadAllBytes(path);
        if (maps)
        {
            CrossCheckMaps(input, n, int.Parse(args[3], System.Globalization.CultureInfo.InvariantCulture),
                           int.Parse(args[4], System.Globalization.CultureInfo.InvariantCulture), args[1]);
            return;
        }
        var actual = Decode(input, n);
        Check(actual == args[1], "Independent shader table digest");
        Reject(input[..^1], n);
        var extra = new byte[input.Length + 1];
        input.CopyTo(extra, 0);
        Reject(extra, n);
        byte[] changed = (byte[])input.Clone();
        BinaryPrimitives.WriteInt32LittleEndian(changed.AsSpan(4), int.MaxValue);
        Reject(changed, n);
        Console.WriteLine($"U CUE PASS count={n} digest={actual} negative=3");
    }
}
