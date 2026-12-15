#pragma once

#include "cases.h"
#include <array>

// Each input slot has a single classification and instance step rate.
// The backing arrays outlive every borrowed D3D12_INPUT_LAYOUT_DESC.
inline D3D12_INPUT_LAYOUT_DESC extended_layout(unsigned variant) {
    static constexpr auto layouts = [] {
        std::array<std::array<D3D12_INPUT_ELEMENT_DESC, 4>, 4> result{};
        for (unsigned v = 0; v < 4; ++v) {
            constexpr auto vertex = D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA;
            constexpr auto instance = D3D12_INPUT_CLASSIFICATION_PER_INSTANCE_DATA;
            const UINT rate = 1u << v;
            result[v][0] = {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, vertex, 0};
            result[v][1] = {"TEXCOORD", 1, v & 1 ? DXGI_FORMAT_R16G16_FLOAT : DXGI_FORMAT_R32G32_FLOAT,
                            0, 12, vertex, 0};
            result[v][2] = {"COLOR", 0, v & 2 ? DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM,
                            1, 0, instance, rate};
            result[v][3] = {"TEXCOORD", 3, DXGI_FORMAT_R32G32_FLOAT, 1, v & 2 ? 8u : 4u, instance, rate};
        }
        return result;
    }();
    return {layouts.at(variant).data(), 4};
}

inline D3D12_RENDER_TARGET_BLEND_DESC extended_blend(unsigned mode) {
    // 0 opaque, 1 straight alpha, 2 premultiplied alpha, 3 additive.
    D3D12_RENDER_TARGET_BLEND_DESC rt{};
    rt.BlendEnable = mode != 0;
    rt.SrcBlend = mode == 1 ? D3D12_BLEND_SRC_ALPHA : D3D12_BLEND_ONE;
    rt.DestBlend = mode == 0 ? D3D12_BLEND_ZERO :
                   mode == 3 ? D3D12_BLEND_ONE : D3D12_BLEND_INV_SRC_ALPHA;
    rt.BlendOp = D3D12_BLEND_OP_ADD;
    rt.SrcBlendAlpha = D3D12_BLEND_ONE;
    rt.DestBlendAlpha = D3D12_BLEND_ZERO;
    rt.BlendOpAlpha = D3D12_BLEND_OP_ADD;
    rt.LogicOp = D3D12_LOGIC_OP_NOOP;
    rt.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
    return rt;
}

inline void make_extended(Case& out, bool compute, int index, ID3D12Device* device) {
    if (index < 0 || index >= 64)
        throw std::runtime_error("Extended index outside 0..63");
    const unsigned i = static_cast<unsigned>(index);
    const unsigned root = i % 4;
    out.compute = compute;
    out.c = {};
    out.g = {};
    out.signature.Reset();
    out.cs.clear();
    out.vs.clear();
    out.ps.clear();
    const std::string rs = (compute ? "cs6_ext" : "gfx6_ext") + std::to_string(root) + ".rs";
    out.root = load_shader_blob(rs);
    if (device) {
        HRESULT hr = device->CreateRootSignature(0, out.root.data(), out.root.size(),
                                                 IID_PPV_ARGS(out.signature.GetAddressOf()));
        if (FAILED(hr))
            throw std::runtime_error("CreateRootSignature " + rs + " HRESULT " + std::to_string(hr));
    }
    const std::string suffix = "6_ext" + std::to_string(i) + ".bin";
    if (compute) {
        out.cs = load_shader_blob("cs" + suffix);
        out.c.pRootSignature = out.signature.Get();
        out.c.CS = {out.cs.data(), out.cs.size()};
        return;
    }

    // Bits 0..1 = root, 2..3 = layout, 4 = second target, 5 = 4x MSAA.
    const unsigned layout = (i / 4) % 4;
    const unsigned mrt = (i / 16) % 2;
    const unsigned msaa = i / 32;
    const unsigned blend = (layout + root + mrt) % 4;
    const unsigned depth = (root + 2 * layout + 2 * mrt + msaa) % 4;
    out.vs = load_shader_blob("vs" + suffix);
    out.ps = load_shader_blob("ps" + suffix);
    auto& g = out.g;
    g.pRootSignature = out.signature.Get();
    g.VS = {out.vs.data(), out.vs.size()};
    g.PS = {out.ps.data(), out.ps.size()};
    g.InputLayout = extended_layout(layout);
    g.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    g.NumRenderTargets = 1 + mrt;
    const bool fp = (layout + root) % 2 != 0;
    g.RTVFormats[0] = fp ? DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
    if (mrt) g.RTVFormats[1] = fp ? DXGI_FORMAT_R8G8B8A8_UNORM : DXGI_FORMAT_R16G16B16A16_FLOAT;
    g.SampleMask = ~0u;
    g.SampleDesc = {msaa ? 4u : 1u, 0};
    g.BlendState.IndependentBlendEnable = mrt != 0;
    for (auto& rt : g.BlendState.RenderTarget) rt = extended_blend(0);
    g.BlendState.RenderTarget[0] = extended_blend(blend);
    if (mrt) g.BlendState.RenderTarget[1] = extended_blend((blend + 1) % 4);

    static constexpr D3D12_CULL_MODE culls[] = {
        D3D12_CULL_MODE_NONE, D3D12_CULL_MODE_FRONT, D3D12_CULL_MODE_BACK
    };
    auto& raster = g.RasterizerState;
    raster.FillMode = D3D12_FILL_MODE_SOLID;
    raster.CullMode = culls[i % 3];
    raster.FrontCounterClockwise = layout >= 2;
    raster.DepthClipEnable = TRUE;
    raster.MultisampleEnable = msaa != 0;

    // 0 disabled, 1 writable, 2 reverse-Z read only, 3 writable with stencil.
    g.DSVFormat = depth == 0 ? DXGI_FORMAT_UNKNOWN :
                  depth == 3 ? DXGI_FORMAT_D24_UNORM_S8_UINT : DXGI_FORMAT_D32_FLOAT;
    auto& ds = g.DepthStencilState;
    ds.DepthEnable = depth != 0;
    ds.DepthWriteMask = (depth & 1) ? D3D12_DEPTH_WRITE_MASK_ALL : D3D12_DEPTH_WRITE_MASK_ZERO;
    ds.DepthFunc = depth == 2 ? D3D12_COMPARISON_FUNC_GREATER_EQUAL : D3D12_COMPARISON_FUNC_LESS_EQUAL;
    ds.StencilEnable = depth == 3;
    ds.StencilReadMask = D3D12_DEFAULT_STENCIL_READ_MASK;
    ds.StencilWriteMask = D3D12_DEFAULT_STENCIL_WRITE_MASK;
    ds.FrontFace = {D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_REPLACE,
                    D3D12_COMPARISON_FUNC_ALWAYS};
    ds.BackFace = ds.FrontFace;
    ds.BackFace.StencilPassOp = D3D12_STENCIL_OP_INCR_SAT;
}
