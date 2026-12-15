// Temporary companion source: SCSKiller 1.4.10 StablePipelineCache.cs
// Copyright (C) 2026 The SCSKiller authors
// SPDX-License-Identifier: GPL-3.0-or-later
// See NOTICE, upstream LICENSE and LICENSE-EXCEPTION.txt at commit
// 70aa79d9222f8a2c659872a5df1ff519d2ae9674. The reader is used unchanged.
using System.Buffers.Binary;
using System.Security.Cryptography;
using SCSKiller.Core.Planning;
using Cache = SCSKiller.Core.Unreal.StablePipelineCache;
using Element = SCSKiller.Core.Planning.PsoDb.LayoutElem;

namespace SCSKiller.Core.Planning
{
    // Only the two reader dependencies used in this test. No planner is linked.
    public static class PsoDb
    {
        public readonly record struct LayoutElem(string Semantic, int Index, uint Format,
            uint Offset, uint Slot = 0, uint Class = 0, uint Step = 0);
    }

    public static class ExactLayouts
    {
        public static uint FormatSize(uint fmt) => fmt switch
        {
            6 => 12, 16 => 8, 28 => 4,
            _ => throw new InvalidOperationException("Unexpected fixture format")
        };
    }
}

static class StableTest
{
    const int Pairs = 8, Variants = 4, Rows = Pairs * Variants;
    const int HeaderSize = 41, Declaration = 112, Tail = Declaration + 4 * 8, BodySize = Tail + 16;
    const int Toc = HeaderSize + Rows * BodySize, FirstKey = Toc + 17, EntrySize = 134;
    const int Total = FirstKey + Rows * EntrySize + 8;
    static readonly Element[] Expected = [
        new("ATTRIBUTE", 0, 6, 0), new("ATTRIBUTE", 1, 16, 12),
        new("ATTRIBUTE", 2, 28, 0, 1, 1, 1), new("ATTRIBUTE", 3, 16, 4, 1, 1, 1)
    ];

    static void Check(bool passed, string what)
    {
        if (!passed) throw new InvalidDataException(what);
    }

    static uint TestKey(int set, int row) => (uint)(0x10000 * (set + 1) + row);
    static int Body(int row) => HeaderSize + row * BodySize;
    static string Hex(byte[] bytes) => Convert.ToHexStringLower(bytes);
    static void Put(byte[] b, int at, uint n) => BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(at), n);

    // Reader-shaped, uncompressed v30 buffers. This is not a UE cache writer.
    // The fixed-state placeholders have no assumed engine serialization.
    static byte[] Fixture(byte[][] hashes, int set)
    {
        using var m = new MemoryStream();
        using var w = new BinaryWriter(m);
        w.Write(0x5049504543414348UL);
        w.Write(30u);
        w.Write(new byte[21]);
        w.Write((ulong)Toc);
        for (int row = 0; row < Rows; ++row)
        {
            Check(m.Position == Body(row), "Body framing");
            int vs = 2 * (row / Variants);
            w.Write(1u); // Graphics
            w.Write(0u);
            w.Write(hashes[vs]);
            w.Write(hashes[vs + 1]);
            w.Write(new byte[60]); // GS, MS, AS unused
            w.Write(4u);
            w.Write(new byte[] { 0, 0, 3, 0, 20, 0, 0, 0,  0, 12, 2, 1, 20, 0, 0, 0,
                                 1, 0, 7, 2, 12, 0, 1, 0,  1, 4, 2, 3, 12, 0, 1, 0 });
            Check(m.Position == Body(row) + Tail, "Declaration framing");
            for (int i = 0; i < 16; ++i) w.Write((byte)(set * 128 + row * 3 + i));
        }
        Check(m.Position == Toc, "TOC offset");
        w.Write(0x544F435354415232UL);
        w.Write((byte)0);
        w.Write(0u);
        w.Write(Rows);
        for (int row = 0; row < Rows; ++row)
        {
            Check(m.Position == FirstKey + row * EntrySize, "TOC entry offset");
            int vs = 2 * (row / Variants);
            w.Write(TestKey(set, row));
            w.Write((ulong)Body(row));
            w.Write((ulong)BodySize);
            w.Write(new byte[52]);
            w.Write(2);
            w.Write(hashes[vs]);
            w.Write(hashes[vs + 1]);
            w.Write(new byte[18]);
        }
        w.Write(0x454F462D4D41524BUL);
        Check(m.Position == Total, "End framing");
        return m.ToArray();
    }

    static List<Cache.Pso> Read(byte[] data)
    {
        var rows = Cache.Read(data) ?? throw new InvalidDataException("Reader rejected fixture");
        Check(rows.Count == Rows, "Unexpected record count");
        return rows;
    }

    static bool Same(Cache.Pso x, Cache.Pso y) =>
        x.Type == y.Type && x.Shaders.SequenceEqual(y.Shaders) &&
        x.Layout != null && y.Layout != null && x.Layout.SequenceEqual(y.Layout);

    static void Main(string[] args)
    {
        if (args.Length == 2 && args[1] == "d")
        {
            foreach (var (tag,count) in new[] { ("a",32),("b",32),("r",48) })
            {
                var bytes = File.ReadAllBytes(Path.Combine(args[0], $"d-{tag}.cache"));
                var entries = Cache.Read(bytes) ?? throw new InvalidDataException("v28");
                Check(entries.Count == count && entries.Select(e=>e.Key).Distinct().Count()==count,
                      "v28 entry count");
                int layouts = 0;
                for (int j=0; j<count; ++j)
                {
                    int entry = 49 + count*393 + 17 + 134*j;
                    int body = checked((int)BinaryPrimitives.ReadUInt64LittleEndian(bytes.AsSpan(entry+4)));
                    var e = entries[j];
                    string vs = Hex(bytes[(body+4)..(body+24)]);
                    string ps = Hex(bytes[(body+24)..(body+44)]);
                    Check(e.Key == BinaryPrimitives.ReadUInt32LittleEndian(bytes.AsSpan(entry)) &&
                          e.Type == Cache.PsoType.Graphics && e.Shaders.Length == 2 &&
                          e.Shaders.Contains(vs) && e.Shaders.Contains(ps), "v28 TOC mismatch");
                    if (e.Shaders[0] == vs) {
                        Check(e.Layout?.SequenceEqual(Expected)==true, "v28 layout mismatch");
                        ++layouts;
                    } else Check(e.Layout==null, "v28 reverse TOC layout");
                }
                Check(layouts==count/2,"TOC control");
                Console.WriteLine($"D SCSKiller {tag} rows={count} matched_order_layouts={layouts} reversed_order_null={count-layouts}");
            }
            return;
        }
        string dir = args.Single();
        var hashes = new List<byte[]>();
        for (int i = 0; i < Pairs; ++i)
            foreach (var stage in new[] { "vs", "ps" })
            {
                var file = $"{stage}6_ext{i}.bin";
                var bytes = File.ReadAllBytes(Path.Combine(dir, file));
                Check(bytes.Length > 32 && bytes.AsSpan(0, 4).SequenceEqual("DXBC"u8), file);
                hashes.Add(SHA1.HashData(bytes));
                Console.WriteLine($"stable synthetic {file} sha1={Hex(hashes[^1])}");
            }
        Check(hashes.Select(Hex).Distinct().Count() == 16, "Repeated test shader");
        var a = Fixture(hashes.ToArray(), 0);
        var b = Fixture(hashes.ToArray(), 1);
        var left = Read(a);
        var right = Read(b);
        var projections = new List<Cache.Pso>();
        var tails = new HashSet<string>();
        for (int row = 0; row < Rows; ++row)
        {
            int vs = 2 * (row / Variants);
            Check(left[row].Key == TestKey(0, row) && right[row].Key == TestKey(1, row),
                  "Unexpected or unchanged synthetic key");
            Check(left[row].Type == Cache.PsoType.Graphics &&
                  left[row].Shaders.SequenceEqual(new[] { Hex(hashes[vs]), Hex(hashes[vs + 1]) }) &&
                  left[row].Layout?.SequenceEqual(Expected) == true, "Projection values");
            Check(Same(left[row], right[row]) && Same(left[row], left[row - row % Variants]),
                  "Projection changed for matching inputs");
            if (!projections.Any(p => Same(left[row], p))) projections.Add(left[row]);
            int body = Body(row);
            Check(a.AsSpan(body, Tail).SequenceEqual(b.AsSpan(body, Tail)), "Body prefix differs");
            foreach (var fixture in new[] { a, b })
                tails.Add(Convert.ToHexString(fixture.AsSpan(body + Tail, 16)));
        }
        Check(tails.Count == 64 && projections.Count == 8, "Fixture diversity");
        Console.WriteLine($"stable v30 synthetic_only bytes={a.Length} a_sha256={Hex(SHA256.HashData(a))} b_sha256={Hex(SHA256.HashData(b))}");
        Console.WriteLine("stable rows=32+32 pairs=8 variants=4 distinct_tails=64 different_keys=32 equal_type_shaders_layout=32 distinct_projections=8");

        var changed = (byte[])a.Clone();
        changed[Body(0) + Declaration + 3] = 9; // ATTRIBUTE0 -> ATTRIBUTE9
        Put(changed, FirstKey, TestKey(2, 0));
        var changedRows = Read(changed);
        Check(changedRows[0].Layout?[0].Index == 9 && !Same(left[0], changedRows[0]) &&
              Enumerable.Range(1, Rows - 1).All(i => Same(left[i], changedRows[i])), "Layout control");
        Check(!Same(left[0], left[4]), "Shader pair control");

        var malformed = (byte[])a.Clone();
        Put(malformed, Toc, 0);
        Check(Cache.Read(malformed) == null, "Corrupt TOC accepted");
        Check(Cache.Read(a.AsSpan(0, a.Length - 1)) == null, "Truncation accepted");
        var future = (byte[])a.Clone();
        Put(future, 8, 32);
        Check(Cache.Version(future) == 32 && Cache.Read(future) == null, "Version control");
        var badElement = (byte[])a.Clone();
        badElement[Body(0) + Declaration + 2] = 0;
        Put(badElement, FirstKey, TestKey(3, 0));
        var partial = Read(badElement);
        Check(partial[0].Layout == null && partial.Skip(1).All(p => p.Layout != null), "Bad element control");
        Console.WriteLine("stable controls changed_layout=1 changed_shader_pair=1 corrupt_toc=null truncated=null v32=null invalid_format=one_null_layout");
        Console.WriteLine("stable PASS reader projection only, no UE serialization or runtime compatibility claim");
    }
}
