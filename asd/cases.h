#pragma once

#include <d3d12.h>
#include <wrl/client.h>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

// Descriptors borrow shader bytes and the optional device object from this owner.
struct Case {
    Case() = default;
    Case(const Case&) = delete;
    Case& operator=(const Case&) = delete;
    bool compute = false;
    D3D12_COMPUTE_PIPELINE_STATE_DESC c{};
    D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
    std::vector<unsigned char> root, cs, vs, ps;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> signature;
};

inline std::vector<unsigned char> load_shader_blob(const std::string& name) {
    std::ifstream file("shaders/" + name, std::ios::binary | std::ios::ate);
    const std::streamoff length = file.tellg();
    if (length <= 0 || length > 1024 * 1024)
        throw std::runtime_error("Missing or invalid file " + name);
    std::vector<unsigned char> bytes(static_cast<size_t>(length));
    file.seekg(0);
    if (!file.read(reinterpret_cast<char*>(bytes.data()), length))
        throw std::runtime_error("Short read " + name);
    return bytes;
}

// Indices are zero based. CS -1 is the only shader without a root signature.
inline void make_case(Case& out, bool compute, int index, bool sm5, ID3D12Device* device) {
    const bool missing = compute && !sm5 && index == -1;
    const int count = sm5 ? 1 : (compute ? 50 : 20);
    if (!missing && (index < 0 || index >= count))
        throw std::runtime_error("Invalid synthetic case index");
    out.compute = compute;
    out.c = {};
    out.g = {};
    out.signature.Reset();
    out.cs.clear();
    out.vs.clear();
    out.ps.clear();
    out.root.clear();
    const std::string model = sm5 ? "5" : "6";
    const std::string suffix = model + "_" + (missing ? "missing" : std::to_string(index)) + ".bin";
    if (!missing) {
        const std::string rs = (compute ? "cs" : "gfx") + model + ".rs";
        out.root = load_shader_blob(rs);
        if (device) {
            HRESULT hr = device->CreateRootSignature(0, out.root.data(), out.root.size(),
                                                     IID_PPV_ARGS(out.signature.GetAddressOf()));
            if (FAILED(hr))
                throw std::runtime_error("CreateRootSignature " + rs + " HRESULT " + std::to_string(hr));
        }
    }
    if (compute) {
        out.cs = load_shader_blob("cs" + suffix);
        out.c.pRootSignature = out.signature.Get();
        out.c.CS = {out.cs.data(), out.cs.size()};
        return;
    }

    out.vs = load_shader_blob("vs" + suffix);
    out.ps = load_shader_blob("ps" + suffix);
    static constexpr D3D12_INPUT_ELEMENT_DESC layout[] = {
        {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA, 0},
        {"COLOR", 0, DXGI_FORMAT_R8G8B8A8_UNORM, 0, 12, D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA, 0},
    };
    static constexpr D3D12_PRIMITIVE_TOPOLOGY_TYPE topology[] = {
        D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE, D3D12_PRIMITIVE_TOPOLOGY_TYPE_LINE,
        D3D12_PRIMITIVE_TOPOLOGY_TYPE_POINT,
    };
    auto& g = out.g;
    g.pRootSignature = out.signature.Get();
    g.VS = {out.vs.data(), out.vs.size()};
    g.PS = {out.ps.data(), out.ps.size()};
    g.InputLayout = {layout, index % 2 ? 2u : 1u};
    g.PrimitiveTopologyType = topology[index % 3];
    g.NumRenderTargets = 1;
    g.RTVFormats[0] = (index / 2) % 2 ? DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
    g.SampleMask = ~0u;
    g.SampleDesc = {index % 5 == 0 ? 4u : 1u, 0};

    auto& raster = g.RasterizerState;
    raster.FillMode = D3D12_FILL_MODE_SOLID;
    raster.CullMode = D3D12_CULL_MODE_NONE;
    raster.DepthClipEnable = TRUE;
    raster.MultisampleEnable = g.SampleDesc.Count > 1;

    auto& ds = g.DepthStencilState;
    ds.DepthWriteMask = D3D12_DEPTH_WRITE_MASK_ZERO;
    ds.DepthFunc = D3D12_COMPARISON_FUNC_ALWAYS;
    ds.StencilReadMask = D3D12_DEFAULT_STENCIL_READ_MASK;
    ds.StencilWriteMask = D3D12_DEFAULT_STENCIL_WRITE_MASK;
    ds.FrontFace = {D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_KEEP,
                    D3D12_COMPARISON_FUNC_ALWAYS};
    ds.BackFace = ds.FrontFace;

    const int blend = (index / 3) % 3; // opaque, alpha, additive
    for (auto& rt : g.BlendState.RenderTarget) {
        rt.BlendEnable = blend != 0;
        rt.SrcBlend = blend == 1 ? D3D12_BLEND_SRC_ALPHA : D3D12_BLEND_ONE;
        rt.DestBlend = blend == 1 ? D3D12_BLEND_INV_SRC_ALPHA :
                       blend == 2 ? D3D12_BLEND_ONE : D3D12_BLEND_ZERO;
        rt.BlendOp = D3D12_BLEND_OP_ADD;
        rt.SrcBlendAlpha = D3D12_BLEND_ONE;
        rt.DestBlendAlpha = D3D12_BLEND_ZERO;
        rt.BlendOpAlpha = D3D12_BLEND_OP_ADD;
        rt.LogicOp = D3D12_LOGIC_OP_NOOP;
        rt.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
    }
}
