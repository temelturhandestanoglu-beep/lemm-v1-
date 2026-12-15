// Only FPipelineCacheFileFormatPSO and RHI enums are upstream. This harness
// supplies bounded little-endian reads and minimal stand-ins for dependencies.
// It neither opens asset packages nor resolves games, engine versions or keys.
global using static CUE4Parse.UE4.Versions.EGame;
using System.Buffers.Binary;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using CUE4Parse.UE4.Objects.Core.RHI;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Shaders;
using CUE4Parse.UE4.Versions;

namespace Newtonsoft.Json
{
    public sealed class JsonConverterAttribute : Attribute { public JsonConverterAttribute(Type _) {} }
}
namespace Newtonsoft.Json.Converters { public sealed class StringEnumConverter {} }
namespace CUE4Parse.UE4.Versions
{
    // Only ordering relative to two upstream branches matters here.
    public enum EGame { Synthetic, GAME_UE5_8, GAME_GearsofWarEDay }
}
namespace CUE4Parse.UE4.Assets.Exports.Texture
{
    public enum EPixelFormat : uint { Unknown = 0, FloatRGBA = 10, DepthStencil = 11, RGBA8 = 37 }
}
namespace CUE4Parse.UE4.Shaders
{
    // Subset of version gates in FPipelineCacheFile.cs, fixed fixture v28.
    public enum EPipelineCacheFileFormatVersions : uint
    {
        LibraryID = 9, SortedVertexDesc = 11, AddingMeshShaders = 20,
        RemovingTessellationShaders = 21, MoreRenderTargetFlags = 23,
        AddingDepthClipMode = 25, RemovingLineAA = 27, AddingDepthBounds = 28
    }
}
namespace CUE4Parse.UE4.Objects.Core.Misc
{
    public readonly struct FSHAHash
    {
        public const int SIZE = 20;
        public readonly string Hex;
        public bool Empty => Hex.All(ch => ch == '0');
        public FSHAHash(FArchive ar, int size = SIZE) => Hex = Convert.ToHexString(ar.ReadArray<byte>(size));
    }
}
namespace CUE4Parse.UE4.Readers
{
    // Each archive is bounded to one body. The upstream packed arrays of
    // FVertexElement and FRenderTarget are raw values, not field constructors.
    public sealed class FArchive(byte[] body)
    {
        public EGame Game => EGame.Synthetic;
        public int Position { get; set; }

        public T Read<T>() where T : unmanaged
        {
            int length = Unsafe.SizeOf<T>();
            if (Position < 0 || Position > body.Length - length)
                throw new EndOfStreamException("Body overrun");
            T value = MemoryMarshal.Read<T>(body.AsSpan(Position, length));
            Position += length;
            return value;
        }

        public byte ReadByte() => Read<byte>();
        public bool ReadBoolean() => Read<int>() switch
        {
            0 => false, 1 => true, _ => throw new InvalidDataException("Invalid Boolean")
        };

        public T[] ReadArray<T>() where T : unmanaged => ReadArray<T>(Read<int>());
        public T[] ReadArray<T>(int count) where T : unmanaged
        {
            if (count < 0 || count > 32) throw new InvalidDataException("Array count");
            var result = new T[count];
            for (int i = 0; i < count; ++i) result[i] = Read<T>();
            return result;
        }
    }
}

static class CueCheck
{
    const int Header = 49, Body = 393;

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static string Decode(byte[] data)
    {
        var ar = new FArchive(data);
        var pso = new FPipelineCacheFileFormatPSO(ar, EPipelineCacheFileFormatVersions.AddingDepthBounds);
        Check(ar.Position == data.Length && ar.Position == Body, "Unread or missing bytes");
        Check(pso.Type == DescriptorType.Graphics, "Expected graphics");
        var g = pso.GraphicsDesc ?? throw new InvalidDataException("Missing descriptor");
        Check(!g.VertexShader.Empty && !g.FragmentShader.Empty && g.VertexShader.Hex != g.FragmentShader.Hex &&
              g.GeometryShader.Empty && g.MeshShader?.Empty == true && g.AmplificationShader?.Empty == true &&
              !g.HullShader.HasValue && !g.DomainShader.HasValue, "Shader stages");

        var expected = new (int, int, int, int, int, int)[] {
            (0, 0, 3, 0, 20, 0), (0, 12, 2, 1, 20, 0), (1, 0, 7, 2, 12, 1), (1, 4, 2, 3, 12, 1)
        };
        Check(g.VertexDescriptor.Length == expected.Length, "Declaration size");
        for (int i = 0; i < expected.Length; i++)
        {
            var v = g.VertexDescriptor[i];
            Check((v.StreamIndex, v.Offset, (int)v.Type, v.AttributeIndex, v.Stride, v.bUseInstanceIndex) ==
                  expected[i], "Vertex declaration");
        }
        int fmt = (int)g.RenderTargetFormats[0];
        Check(g.RenderTargetsActive == 1 && fmt is 10 or 37 &&
              g.PrimitiveType == EPrimitiveType.PT_TriangleList && !g.bDepthBounds, "RT or primitive");
        var raster = g.RasterizerState;
        Check(g.MSAASamples is 1 or 4 && (g.MSAASamples == 4) == raster.bAllowMSAA &&
              raster.FillMode == ERasterizerFillMode.FM_Solid &&
              raster.CullMode == ERasterizerCullMode.CM_None &&
              raster.DepthClipMode == ERasterizerDepthClipMode.DepthClip, "Rasterizer");
        var rt = g.BlendState.RenderTargets[0];
        bool alpha = rt.ColorSrcBlend == EBlendFactor.BF_SourceAlpha;
        Check((alpha || rt.ColorSrcBlend == EBlendFactor.BF_One) &&
              rt.ColorDestBlend == (alpha ? EBlendFactor.BF_InverseSourceAlpha : EBlendFactor.BF_Zero) &&
              rt.AlphaSrcBlend == EBlendFactor.BF_One && rt.AlphaDestBlend == EBlendFactor.BF_Zero &&
              rt.ColorWriteMask == EColorWriteMask.CW_RGBA && rt.ColorBlendOp == EBlendOperation.BO_Add &&
              rt.AlphaBlendOp == EBlendOperation.BO_Add && !g.BlendState.bUseAlphaToCoverage &&
              !g.BlendState.bUseIndependentRenderTargetBlendStates, "Blend state");
        var ds = g.DepthStencilState;
        bool depth = ds.bEnableDepthWrite;
        Check((int)g.DepthStencilFormat == (depth ? 11 : 0) &&
              ds.DepthTest == (depth ? ECompareFunction.CF_LessEqual : ECompareFunction.CF_Always) &&
              !ds.bEnableFrontFaceStencil && !ds.bEnableBackFaceStencil, "Depth and stencil");
        return FormattableString.Invariant($"{fmt}\t{g.MSAASamples}\t{(alpha ? 1 : 0)}\t{(depth ? 1 : 0)}\n");
    }

    static void Main(string[] args)
    {
        string dir = args.Single();
        Check(BitConverter.IsLittleEndian && Unsafe.SizeOf<FVertexElement>() == 8 &&
              Unsafe.SizeOf<FRenderTarget>() == 7, "Unsupported byte layout");
        foreach (var (name, count) in new[] { ("d-a", 32), ("d-b", 32), ("d-r", 48) })
        {
            string path = Path.Combine(dir, name);
            var cache = File.ReadAllBytes(path + ".cache");
            Check(BinaryPrimitives.ReadUInt32LittleEndian(cache.AsSpan(8)) == 28 &&
                  BinaryPrimitives.ReadUInt64LittleEndian(cache.AsSpan(33)) == (ulong)(Header + Body * count),
                  "Fixture framing");
            var lines = new StringBuilder();
            for (int i = 0; i < count; ++i)
                lines.Append(Decode(cache.AsSpan(Header + Body * i, Body).ToArray()));
            try
            {
                Decode(cache.AsSpan(Header, Body - 1).ToArray());
                throw new InvalidDataException("Short final Boolean accepted");
            }
            catch (EndOfStreamException) {}
            File.WriteAllText(path + ".cue", lines.ToString(), new UTF8Encoding(false));
            Console.WriteLine($"D CUE4Parse {name} bodies={count} bytes_each={Body} truncated_rejected=1");
        }
    }
}
