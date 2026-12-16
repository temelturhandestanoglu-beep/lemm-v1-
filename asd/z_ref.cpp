// WARP reference for the MIT D3D12PipelineStateCache profile. See NOTICE.
// Copyright (c) Microsoft. All rights reserved. MIT License.
// Reuse lab utilities in a separate executable, without changing the pinned lab.exe.
#define LAB_PHASE3
#define main z_unused_lab_main
#include "lab.cpp"
#undef main
#include "aa_draw.h"
#include "aa_replay.h"
#include "ab_alt.h"
#include "ab_ref.h"
#include "ac_ref.h"
#include "ad_compute.h"
#include "ad_ref.h"

namespace {
using Buffer = std::vector<unsigned char>;

Buffer signature_blob() {
    D3D12_DESCRIPTOR_RANGE1 range{D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0,
                                 D3D12_DESCRIPTOR_RANGE_FLAG_NONE, D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND};
    D3D12_ROOT_PARAMETER1 p[3]{};
    for (UINT i = 0; i < 2; ++i) {
        p[i].ParameterType = D3D12_ROOT_PARAMETER_TYPE_CBV;
        p[i].Descriptor = {i, 0, D3D12_ROOT_DESCRIPTOR_FLAG_DATA_STATIC};
        p[i].ShaderVisibility = D3D12_SHADER_VISIBILITY_ALL;
    }
    p[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    p[2].DescriptorTable = {1, &range};
    p[2].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
    D3D12_STATIC_SAMPLER_DESC sampler{};
    sampler.Filter = D3D12_FILTER_MIN_MAG_MIP_POINT;
    sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_BORDER;
    sampler.ComparisonFunc = D3D12_COMPARISON_FUNC_NEVER;
    sampler.BorderColor = D3D12_STATIC_BORDER_COLOR_TRANSPARENT_BLACK;
    sampler.MaxLOD = 9999.0f;
    sampler.ShaderVisibility = D3D12_SHADER_VISIBILITY_ALL;
    D3D12_VERSIONED_ROOT_SIGNATURE_DESC desc{};
    desc.Version = D3D_ROOT_SIGNATURE_VERSION_1_1;
    desc.Desc_1_1 = {3, p, 1, &sampler, D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT};
    ComPtr<ID3DBlob> blob, error;
    require_ok("Z serialize", D3D12SerializeVersionedRootSignature(&desc, &blob, &error));
    auto b = static_cast<const unsigned char*>(blob->GetBufferPointer());
    return Buffer(b, b + blob->GetBufferSize());
}

Buffer read_program(const std::string& name) {
    std::ifstream file("z-sample/" + name + ".bin", std::ios::binary | std::ios::ate);
    const std::streamoff size = file.tellg();
    if (size < 32 || size > 1048576) throw std::runtime_error("Z program length");
    Buffer data(static_cast<size_t>(size));
    file.seekg(0);
    if (!file.read(reinterpret_cast<char*>(data.data()), size)) throw std::runtime_error("Z read");
    return data;
}

// Modes 0..7 exercise the candidate settings, 8 is an unseen sRGB control.
// 9..12 select effects by bit to make the key check independent of ordering.
// 13 and 14 run offscreen comparisons, outside all d3dconfig captures.
void reference(const Buffer& rs, unsigned route = 0) {
    asd_gc::require(route <= 14, "AA route");
    const DXGI_FORMAT formats[] = {DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_R16G16B16A16_FLOAT,
                                  DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM,
                                  DXGI_FORMAT_R8G8B8A8_UNORM_SRGB};
    auto app = c_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    require_ok("Z identity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
    require_ok("Z set", id->SetApplicationIdentity(&app, c_id));
    auto device = warp();
    ComPtr<ID3D12RootSignature> root;
    require_ok("Z root", device->CreateRootSignature(0, rs.data(), rs.size(), IID_PPV_ARGS(&root)));
    const char* effects[] = {"Simple","Uber","Blit","Invert","GrayScale","EdgeDetect",
                             "Blur","Warp","Pixelate","Distort","Wave"};
    std::unique_ptr<aa::ReplayImages> images;
    if (route >= 13) images = std::make_unique<aa::ReplayImages>(device.Get(), root.Get(), route == 14);
    std::ofstream file;
    if (!images) file.open("z-reference.raw", std::ios::binary);
    for (unsigned m = 0; m < 9; ++m) {
      if (route < 9 ? m != route : m >= 8) continue;
      for (unsigned i = 0; i < _countof(effects); ++i) {
        if (route >= 9 && route <= 12 && !((i+1) & (1u << (route-9)))) continue;
        auto vs = read_program(i ? "QuadVertexShader" : "SimpleVertexShader");
        auto ps = read_program(std::string(effects[i]) + "PixelShader");
        D3D12_INPUT_ELEMENT_DESC layout[] = {
            {"POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,0,0,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0},
            {i ? "TEXCOORD" : "COLOR",0,i ? DXGI_FORMAT_R32G32_FLOAT : DXGI_FORMAT_R32G32B32_FLOAT,
             0,D3D12_APPEND_ALIGNED_ELEMENT,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0}
        };
        D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
        g.pRootSignature = root.Get();
        g.SampleMask = UINT_MAX;
        g.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        g.RasterizerState.CullMode = D3D12_CULL_MODE_BACK;
        g.RasterizerState.DepthClipEnable = TRUE;
        g.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        g.NumRenderTargets = 1;
        g.RTVFormats[0] = formats[m == 8 ? 4 : (m % 4)];
        g.SampleDesc.Count = m >= 4 && m < 8 ? 4u : 1u;
        g.RasterizerState.MultisampleEnable = g.SampleDesc.Count > 1;
        for (auto& rt : g.BlendState.RenderTarget) {
            rt.SrcBlend = rt.SrcBlendAlpha = D3D12_BLEND_ONE;
            rt.DestBlend = rt.DestBlendAlpha = D3D12_BLEND_ZERO;
            rt.BlendOp = rt.BlendOpAlpha = D3D12_BLEND_OP_ADD;
            rt.LogicOp = D3D12_LOGIC_OP_NOOP;
            rt.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        }
        g.InputLayout = {layout, 2};
        g.VS = {vs.data(), vs.size()};
        g.PS = {ps.data(), ps.size()};
        ComPtr<ID3D12PipelineState> pso;
        require_ok("Z reference", device->CreateGraphicsPipelineState(&g, IID_PPV_ARGS(&pso)));
        if (images) {
            images->compare(pso.Get(), i, m, g.RTVFormats[0], g.SampleDesc.Count);
            continue;
        }
        asd_gc::Encoder encoder;
        encoder.encode(g, rs);
        const auto& body = encoder.body.data;
        const UINT size = asd_gc::narrow(body.size());
        file.write(reinterpret_cast<const char*>(&size), sizeof(size));
        file.write(reinterpret_cast<const char*>(body.data()), size);
        if (!file) throw std::runtime_error("Z witness");
        std::printf("Z WARP effect=%s created=1\n", effects[i]);
      }
    }
    if (images) images->finish();
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "ab-alt") {
            ab::alternate();
            return 0;
        }
        if (argc == 2 && std::string(argv[1]) == "ae-roots") {
            const auto dir = std::filesystem::current_path().filename();
            asd_gc::require((dir == "ae-full" || dir == "ae-strip") &&
                            std::filesystem::is_empty(std::filesystem::current_path()), "AE fresh directory");
            auto write = [](const char* name, const ab::Blob& root) {
                std::ofstream f(name,std::ios::binary);
                f.write(reinterpret_cast<const char*>(root.data()),root.size());
                f.close();
                asd_gc::require(f.good(), "AE writing root");
            };
            write("ssao.rs",ad::engine_root(0));
            write("bitonic.rs",ad::engine_root(2));
            write("post.rs",ad::engine_root(7));
            write("common.rs",ad::engine_root(8));
            write("display.rs",ab::runtime_root());
            std::printf("AE ROOTS count=5 device=0\n");
            return 0;
        }
        if (argc == 2 && std::string(argv[1]) == "ad-convert") {
            ad::translate();
            return 0;
        }
        if (argc == 3 && std::string(argv[1]) == "ad") {
            const std::string route = argv[2];
            if (route.size()!=1 || route[0]<'0' || route[0]>'5') return 2;
            ad::capture(unsigned(route[0]-'0'));
            return 0;
        }
        if (argc == 3 && std::string(argv[1]) == "ac") {
            const std::string route = argv[2];
            if (route.size()!=1 || route[0]<'0' || route[0]>'6') return 2;
            ac::reference(unsigned(route[0]-'0'));
            return 0;
        }
        if (argc == 3 && std::string(argv[1]) == "ab") {
            const std::string route = argv[2];
            if (route.size()!=1 || route[0]<'0' || route[0]>'9') return 2;
            ab::reference(unsigned(route[0]-'0'));
            return 0;
        }
        const auto root = signature_blob();
        if (argc == 2 && std::string(argv[1]) == "root") {
            std::ofstream dst("z.rs", std::ios::binary);
            dst.write(reinterpret_cast<const char*>(root.data()), root.size());
            dst.close();
            if (!dst) throw std::runtime_error("Z root file");
            std::printf("Z ROOT version=1.1 bytes=%zu device=0\n", root.size());
        } else if (argc == 2 && std::string(argv[1]) == "reference") {
            reference(root);
        } else if (argc == 3 && std::string(argv[1]) == "aa") {
            const std::string route = argv[2];
            const auto index = std::stoul(route);
            if (index > 14 || std::to_string(index) != route) return 2;
            reference(root, index);
        } else {
            return 2;
        }
        return 0;
    } catch (const std::exception& err) {
        std::printf("Z error %s\n", err.what());
        return 1;
    }
}
