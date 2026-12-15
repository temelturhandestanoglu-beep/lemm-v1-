// Test doubles for dependencies outside the pinned methods. This harness
// deliberately cannot load games or plans. It accepts only a fixed stock
// rule and synthetic stage counts with no extension or heap usage.
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace SCSKiller.Core.Planning;

enum Stage { Vertex, Pixel, Compute, Hull, Domain, Mesh, Amplification, Geometry }
static class RulesFile
{
    internal static Stage StageOf(string label) => label switch
    {
        "VS" => Stage.Vertex, "PS" => Stage.Pixel, "CS" => Stage.Compute,
        "MS" => Stage.Mesh, "AS" => Stage.Amplification, "GS" => Stage.Geometry,
        _ => throw new InvalidDataException("Unsupported stage")
    };
}

sealed record StockRule(string[] Stages, uint MaxSrvs, uint MaxSamplers, string[] UavStages,
    bool TablesWhenUsed, bool Ags, bool RootConstants, bool Diagnostic, bool HeapFlags,
    bool LayoutNeedsVertexInput = false, bool NvExtension = false, bool DenyMesh = false);
sealed record SamplerSet(uint Register, uint Space);
sealed record SignatureRule(StockRule Stock, SamplerSet StaticSamplers, string[]? Select = null);
sealed record PlanRule(SignatureRule RootSignature);

readonly record struct ResourceCounts(int Srv, int Sampler, int Uav, int Cb)
{
    // The synthetic fixtures exercise no optional engine flags.
    public int Flags => 0;
}
readonly record struct VertexInput(int SysValue);
sealed record ShaderInfo(ResourceCounts Counts)
{
    // For this rule LayoutNeedsVertexInput must be false.
    public VertexInput[] Inputs => throw new InvalidOperationException("Unexpected layout query");
}
static class UeFlags
{
    public const int BindlessResources = 1 << 0, BindlessSamplers = 1 << 1, RootConstants = 1 << 2,
                     DiagnosticBuffer = 1 << 3, AmdIntrinsics = 1 << 4, NvIntrinsics = 1 << 5;
}

public static unsafe partial class RootSig
{
    static IEnumerable<uint[]> BindlessTables(Stage stage, ShaderInfo info)
        => throw new InvalidOperationException("Unexpected bindless request");
    static IEnumerable<uint[]> SpaceBindlessTables(Stage stage, ShaderInfo info)
        => throw new InvalidOperationException("Unexpected bindless request");

    static void Check(bool ok, string what)
    {
        if (!ok) throw new InvalidDataException(what);
    }

    static int Number(string token, int upper)
    {
        int value = int.Parse(token, NumberStyles.None, CultureInfo.InvariantCulture);
        Check(value >= 0 && value <= upper, "Binding or index outside lab bounds");
        return value;
    }

    static ShaderInfo Shader(string[] fields, int start)
        => new(new ResourceCounts(Number(fields[start], 64), Number(fields[start + 1], 32),
                                  Number(fields[start + 2], 16), Number(fields[start + 3], 16)));

    static void Main(string[] args)
    {
        Check(Environment.Is64BitProcess && OperatingSystem.IsWindows(), "Expected Windows x64");
        string dir = args.Single();
        using var selected = JsonDocument.Parse(File.ReadAllBytes("selected.json"));
        var options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow
        };
        var sig = selected.RootElement.GetProperty("rootSignature").Deserialize<SignatureRule>(options)
                  ?? throw new InvalidDataException("Missing rule");
        var p = sig.Stock;
        Check(p.MaxSrvs == 64 && p.MaxSamplers == 32 && p.TablesWhenUsed &&
              p.Stages.SequenceEqual(new[] { "PS", "VS", "GS", "MS", "AS" }) &&
              p.UavStages.SequenceEqual(new[] { "PS", "CS", "VS" }) &&
              !p.LayoutNeedsVertexInput && !p.DenyMesh && !p.NvExtension && sig.Select == null,
              "Expected default ue-5.5 stock rule");
        var rule = new PlanRule(sig);
        var ss = sig.StaticSamplers;
        var samplers = UeSamplers(ss.Register, ss.Space);
        Check(ss.Register == 0 && ss.Space == 1000 && samplers.Length == 6 * 52, "Static samplers");
        Console.WriteLine("E STOCK rule=ue-5.5 tier=3 meshTier=true flags=0 nvExtension=false static=6 space=1000");
        Console.WriteLine($"E STOCK serializer={Path.Combine(Environment.SystemDirectory, "d3d12.dll")}");
        var outputs = new Dictionary<int, byte[]>();
        var digests = new HashSet<string>();
        foreach (var line in File.ReadLines(Path.Combine(dir, "e-bindings.txt")))
        {
            var fields = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            bool cs = fields.Length == 6 && fields[1] == "CS";
            Check(cs || (fields.Length == 11 && fields[1] == "VS" && fields[6] == "PS"),
                  "Expected CS or VS PS with counts per stage");
            int id = Number(fields[0], 127);
            Check(!outputs.ContainsKey(id), "Duplicate id");
            var stages = new Dictionary<Stage, ShaderInfo> { [RulesFile.StageOf(fields[1])] = Shader(fields, 2) };
            if (!cs) stages.Add(Stage.Pixel, Shader(fields, 7));
            Desc desc = BuildStock(rule, p, stages, meshTier: true, maxSrvs: 0, nvExtension: false);
            byte[] blob = Serialize(desc, samplers);
            Check(blob.Length >= 44 && blob.AsSpan(0, 4).SequenceEqual("DXBC"u8), "Invalid serialized root");
            outputs.Add(id, blob);
            string digest = Convert.ToHexStringLower(SHA256.HashData(blob));
            digests.Add(digest);
            Console.WriteLine($"E STOCK id={id} flags=0x{desc.Flags:X} params={desc.Rows.Count} bytes={blob.Length} sha256={digest}");
        }
        Check(outputs.Count > 0, "No synthetic inputs");
        foreach (var (id, blob) in outputs)
        {
            using var file = new FileStream(Path.Combine(dir, "shaders", $"e-ref{id}.rs"),
                                            FileMode.CreateNew, FileAccess.Write);
            file.Write(blob);
        }
        Console.WriteLine($"E STOCK serialized={outputs.Count} unique={digests.Count}");
    }
}
