#pragma once

#include "extended.h"

// Four independent axes per fixed VS/PS pair. Each bit changes an active
// render setting. No edits to bytecode, root signature, layout, or PSO flags.
// The number of opaque AMD keys remains an experimental result.
inline void make_state(Case& out, int pair, unsigned perm, ID3D12Device* device) {
    if (pair < 0 || pair >= 8 || perm >= 16)
        throw std::runtime_error("Expected pair 0..7 and permutation 0..15");
    make_extended(out, false, pair, device);
    auto& g = out.g;
    if (g.NumRenderTargets != 1)
        throw std::runtime_error("Fixed-state test requires one SV_Target");

    const bool fp16 = (perm & 1u) != 0;
    const bool msaa = (perm & 2u) != 0;
    const bool alpha = (perm & 4u) != 0;
    const bool depth = (perm & 8u) != 0;

    g.RTVFormats[0] = fp16 ? DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
    g.SampleDesc = {msaa ? 4u : 1u, 0u};
    g.RasterizerState.MultisampleEnable = msaa;
    g.BlendState.RenderTarget[0] = extended_blend(alpha ? 1u : 0u);
    g.DSVFormat = depth ? DXGI_FORMAT_D32_FLOAT : DXGI_FORMAT_UNKNOWN;
    auto& ds = g.DepthStencilState;
    ds.StencilEnable = FALSE;
    ds.DepthEnable = depth;
    ds.DepthWriteMask = depth ? D3D12_DEPTH_WRITE_MASK_ALL : D3D12_DEPTH_WRITE_MASK_ZERO;
    ds.DepthFunc = D3D12_COMPARISON_FUNC_LESS_EQUAL;
}
