// RegionConvert on the real WARP device. Exercise both shipped DXBC and runtime HLSL from the product header.
// Intentionally independent of the OptiScaler process and its SDK/plugin initializers.
#include "warp214.h"
#include "../OptiScaler/shaders/region_convert/precompile/region_convert_Shader.h"
#include <cstddef>
#include <fstream>
#include <iterator>

using namespace Warp214;
namespace
{
// Independent wire layout of b0. The CPU test checks the matching product struct.
struct Params
{
    int32_t src[2]{}, srcSize[2]{}, dst[2]{}, dstSize[2]{};
    float scale[4]{1, 1, 1, 1}, bias[4]{};
    int32_t field[2]{}, fieldSize[2]{1, 1};
    float fieldScale[2]{1, 1}, fieldBias[2]{};
    uint32_t srgb = 0, mode = 0;
};
static_assert(sizeof(Params) == 104 && offsetof(Params, mode) == 100);

struct Float4 { float r, g, b, a; };
struct Image
{
    UINT w, h;
    DXGI_FORMAT format;
    const void* pixels;
};

ComPtr<ID3DBlob> RuntimeShader()
{
    // Read the exact source passed to CompileShader, including its runtime-only declarations.
    std::ifstream file("OptiScaler/shaders/region_convert/RegionConvert_Common.h", std::ios::binary);
    if (!file)
        Fail("run the region test from the repository root");
    const std::string header((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
    const std::string prefix = "regionConvertCode = R\"(";
    const auto i = header.find(prefix);
    if (i == std::string::npos)
        Fail("missing regionConvertCode");
    const auto begin = i + prefix.size(), end = header.find(")\";", begin);
    if (end == std::string::npos)
        Fail("unterminated regionConvertCode");
    ComPtr<ID3DBlob> code, diagnostics;
    const HRESULT hr = D3DCompile(header.data() + begin, end - begin, "RegionConvert_Common.h", nullptr, nullptr,
                                  "CSMain", "cs_5_0", D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &diagnostics);
    if (diagnostics)
        std::fwrite(diagnostics->GetBufferPointer(), 1, diagnostics->GetBufferSize(), stderr);
    Check(hr, "compile runtime RegionConvert");
    return code;
}

struct Pass
{
    Gpu& gpu;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pso;

    Pass(Gpu& g, const void* bytes, size_t count) : gpu(g)
    {
        D3D12_DESCRIPTOR_RANGE table[3]{};
        table[0].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_SRV;
        table[0].NumDescriptors = 2;
        table[1].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_UAV;
        table[1].NumDescriptors = 1;
        table[1].OffsetInDescriptorsFromTableStart = 2;
        table[2].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_CBV;
        table[2].NumDescriptors = 1;
        table[2].OffsetInDescriptorsFromTableStart = 3;
        D3D12_ROOT_PARAMETER parameter{};
        parameter.ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        parameter.DescriptorTable = {3, table};
        D3D12_ROOT_SIGNATURE_DESC rd{};
        rd.NumParameters = 1;
        rd.pParameters = &parameter;
        root = gpu.RootSignature(rd);
        D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
        desc.pRootSignature = root.Get();
        desc.CS = {bytes, count};
        Check(gpu.device->CreateComputePipelineState(&desc, IID_PPV_ARGS(&pso)), "region PSO");
    }

    std::vector<unsigned char> Run(const Params& p, const Image& src, UINT w, UINT h, DXGI_FORMAT format,
                                   const Image* field = nullptr)
    {
        const auto cmd = gpu.cmd.Get();
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        auto input = [&](const Image& image)
        {
            auto texture = gpu.Texture(image.w, image.h, image.format, D3D12_RESOURCE_FLAG_NONE, read);
            gpu.Upload(cmd, texture.Get(), read, image.pixels);
            return texture;
        };
        auto source = input(src);
        auto lens = field ? input(*field) : source;
        auto result = gpu.Texture(w, h, format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, write);
        // A skipped store at the edge or in the bars must fail even on zero-filled resources.
        const std::vector<unsigned char> poison(size_t(w) * h * TexelBytes(format), 0xcd);
        gpu.Upload(cmd, result.Get(), write, poison.data());
        auto constants = gpu.Buffer(256, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        void* mapped = nullptr;
        D3D12_RANGE noRead{};
        Check(constants->Map(0, &noRead, &mapped), "map region constants");
        std::memset(mapped, 0, 256);
        std::memcpy(mapped, &p, sizeof p);
        constants->Unmap(0, nullptr);

        D3D12_DESCRIPTOR_HEAP_DESC hd{};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 4;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        ComPtr<ID3D12DescriptorHeap> heap;
        Check(gpu.device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "region descriptor heap");
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        const auto step = gpu.device->GetDescriptorHandleIncrementSize(hd.Type);
        for (auto* r : {source.Get(), lens.Get()})
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC view{};
            view.Format = r->GetDesc().Format;
            view.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            view.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            view.Texture2D.MipLevels = 1;
            gpu.device->CreateShaderResourceView(r, &view, cpu);
            cpu.ptr += step;
        }
        D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};
        uav.Format = format;
        uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        gpu.device->CreateUnorderedAccessView(result.Get(), nullptr, &uav, cpu);
        cpu.ptr += step;
        D3D12_CONSTANT_BUFFER_VIEW_DESC cbv{constants->GetGPUVirtualAddress(), 256};
        gpu.device->CreateConstantBufferView(&cbv, cpu);

        ID3D12DescriptorHeap* heaps[] = {heap.Get()};
        cmd->SetDescriptorHeaps(1, heaps);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetPipelineState(pso.Get());
        cmd->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        cmd->Dispatch((w + 15) / 16, (h + 15) / 16, 1);
        Barrier(cmd, result.Get(), write, read);
        Readback rb;
        gpu.Record(cmd, result.Get(), read, rb);
        gpu.Run(); // the input, field, output, descriptors and CBV remain alive through the fence
        return gpu.Bytes(rb);
    }
};

void Letterbox(Pass& pass)
{
    // A 7x9 crop in a BGRA8 surface, magnified in X and reduced in Y. The borders are asymmetric.
    Params p{{3, 1}, {7, 9}, {4, 3}, {17, 5}};
    std::vector<unsigned char> bgra(13 * 11 * 4, 0xee);
    for (int y = 0; y < 9; ++y)
        for (int x = 0; x < 7; ++x)
        {
            auto* q = bgra.data() + 4 * ((1 + y) * 13 + x + 3);
            q[0] = static_cast<unsigned char>(191 + x);
            q[1] = static_cast<unsigned char>(40 + y * 11);
            q[2] = static_cast<unsigned char>(9 + x * 3 + y);
            q[3] = static_cast<unsigned char>(x == 0 ? 0 : x == 6 ? 255 : 40 + x + 17 * y);
        }
    // Repeat with the same active rectangle inside a full dispatch tile. The second readback also
    // exposes writes in the padding that the first, odd-sized UAV would discard.
    for (const UINT w : {23u, 32u})
    {
        const UINT h = w == 23 ? 13u : 16u;
        const auto actual = pass.Run(p, {13, 11, DXGI_FORMAT_B8G8R8A8_UNORM, bgra.data()},
                                     w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
        std::vector<unsigned char> expected(size_t(w) * h * 4, 0);
        for (int y = 0; y < 5; ++y)
            for (int x = 0; x < 17; ++x)
            {
                const int sx = 3 + (2 * x + 1) * 7 / 34, sy = 1 + (2 * y + 1) * 9 / 10;
                const auto* in = bgra.data() + 4 * (sy * 13 + sx);
                auto* out = expected.data() + 4 * ((3 + y) * w + 4 + x);
                out[0] = in[2]; out[1] = in[1]; out[2] = in[0]; out[3] = in[3];
            }
        auto diff = Diff(actual, expected, w, 4);
        if (!diff.empty())
            Fail("BGRA to RGBA crop, bars, scale or alpha: " + diff);
    }
}

void Color(Pass& pass)
{
    const Float4 src[] = {{-0.2f, 1.4f, 0.f, 0.f}, {.002f, .004f, .25f, 63.f / 255},
                          {.95f, .5f, .125f, 177.f / 255}, {1.f, 0.f, .6f, 1.f}};
    Params p{{0, 0}, {4, 1}, {0, 0}, {4, 1}};
    p.srgb = 1;
    auto actual = pass.Run(p, {4, 1, DXGI_FORMAT_R32G32B32A32_FLOAT, src}, 4, 1, DXGI_FORMAT_R8G8B8A8_UNORM);
    for (int x = 0; x < 4; ++x)
    {
        const float rgba[] = {src[x].r, src[x].g, src[x].b, src[x].a};
        for (int c = 0; c < 4; ++c)
        {
            double v = std::clamp(double(rgba[c]), 0., 1.);
            if (c < 3)
                v = v <= .0031308 ? 12.92 * v : 1.055 * std::pow(v, 1. / 2.4) - .055;
            const int expected = int(std::lround(v * 255.));
            const int tolerance = c < 3 && v > 0. && v < .99999 ? 1 : 0;
            if (std::abs(int(actual[4 * x + c]) - expected) > tolerance)
                Fail("sRGB, clipping or linear alpha, component " + std::to_string(4 * x + c));
        }
    }

    const Float4 hdr{2.f, -.5f, 1.5f, .25f};
    Params q{{0, 0}, {1, 1}, {0, 0}, {1, 1}};
    actual = pass.Run(q, {1, 1, DXGI_FORMAT_R32G32B32A32_FLOAT, &hdr}, 1, 1, DXGI_FORMAT_R16G16B16A16_FLOAT);
    const uint16_t expectedHdr[] = {0x4000, 0xb800, 0x3e00, 0x3400};
    if (actual.size() != sizeof expectedHdr || std::memcmp(actual.data(), expectedHdr, sizeof expectedHdr))
        Fail("FP16 HDR range or alpha");
}

void Distortion(Pass& pass)
{
    // Only a 2x2 window of the lower resolution field is valid. RG varies independently.
    std::vector<Float4> field(5 * 5, Float4{15.f, 15.f, 0.f, 0.f});
    for (int y = 0; y < 2; ++y)
        for (int x = 0; x < 2; ++x)
            field[(2 + y) * 5 + 1 + x] = {float(x), float(y), 0.f, 0.f};
    const Image lens{5, 5, DXGI_FORMAT_R32G32B32A32_FLOAT, field.data()};
    Params p{{2, 1}, {16, 8}, {0, 0}, {16, 8}};
    p.mode = 1;
    p.field[0] = 1; p.field[1] = 2;
    p.fieldSize[0] = p.fieldSize[1] = 2;
    p.fieldScale[0] = 6.f / 16; p.fieldBias[0] = -3.f / 16;
    p.fieldScale[1] = 2.f / 8; p.fieldBias[1] = -1.f / 8;
    std::vector<float> depth(19 * 10, -1.f);
    std::vector<Float4> velocity(19 * 10, Float4{40.f, -40.f, 0.f, 0.f});
    for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 16; ++x)
        {
            const int i = (y + 1) * 19 + 2 + x;
            depth[i] = (16 * y + x + 1) / 128.f;
            velocity[i] = {x % 2 ? 2.f : -1.5f, y % 2 ? -.5f : 1.25f, 0.f, 0.f};
        }
    auto actual = pass.Run(p, {19, 10, DXGI_FORMAT_R32_FLOAT, depth.data()}, 16, 8, DXGI_FORMAT_R32_FLOAT, &lens);
    // The ramp has a closed form. The outer pixels go beyond the image, so they must clamp to the crop.
    auto lookup = [](int i, int size, int amplitude)
    {
        const double ramp = std::clamp((2. * i + 1.) / size - .5, 0., 1.);
        return std::clamp(int(std::floor(i + .5 + (2 * ramp - 1) * amplitude)), 0, size - 1);
    };
    for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 16; ++x)
        {
            const float expected = (16 * lookup(y, 8, 1) + lookup(x, 16, 3) + 1) / 128.f;
            if (std::memcmp(actual.data() + 4 * (16 * y + x), &expected, 4))
                Fail("distorted R32 depth, field interpolation or clamp at pixel " + std::to_string(16 * y + x));
        }

    // Constant displacement moves the sample by (+1,-1), then cancels in the inverse mapping of velocity.
    // Wrong X/Y normalization, ignored field, swapped channels or signed clipping have distinct outputs.
    p.mode = 2;
    p.fieldSize[0] = p.fieldSize[1] = 1;
    p.fieldBias[0] = 1.f / 16; p.fieldBias[1] = -1.f / 8;
    p.scale[0] = 1.f / 16; p.scale[1] = 1.f / 8;
    actual = pass.Run(p, {19, 10, DXGI_FORMAT_R32G32B32A32_FLOAT, velocity.data()},
                      16, 8, DXGI_FORMAT_R16G16_FLOAT, &lens);
    for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 16; ++x)
        {
            const int sx = std::min(x + 1, 15), sy = std::max(y - 1, 0);
            const uint16_t expected[2] = {uint16_t(sx % 2 ? 0x4000 : 0xbe00),
                                          uint16_t(sy % 2 ? 0xb800 : 0x3d00)};
            if (std::memcmp(actual.data() + 4 * (16 * y + x), expected, 4))
                Fail("distorted FP16 velocity at pixel " + std::to_string(16 * y + x));
        }
}
} // namespace

int main()
{
    Gpu gpu;
    gpu.Init(true, true);
    if (!gpu.debugLayer || !gpu.gpuBased)
        Fail("RegionConvert requires the debug layer and verified GPU-based validation");
    auto runtime = RuntimeShader();
    for (bool embedded : {true, false})
    {
        std::printf("RegionConvert %s, %s\n", embedded ? "DXBC" : "runtime HLSL", gpu.Mode());
        std::fflush(stdout);
        const void* bytes = embedded ? static_cast<const void*>(region_convert_cso) : runtime->GetBufferPointer();
        Pass pass(gpu, bytes, embedded ? sizeof(region_convert_cso) : runtime->GetBufferSize());
        Letterbox(pass);
        Color(pass);
        Distortion(pass);
        gpu.Run(); // collect late GBV messages before the next PSO
    }
    gpu.Messages();
    if (gpu.warnings || gpu.errors)
        Fail("RegionConvert validation warning or error");
    std::printf("PASS RegionConvert WARP, 12 readbacks, black bars, XY, BGRA, sRGB, alpha, HDR, depth and velocity, "
                "%llu warnings, %llu errors\n", gpu.warnings, gpu.errors);
    return 0;
}
