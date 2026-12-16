#pragma once
// Independent WARP witness for the MiniEngine presentation and compute shaders.
// Microsoft DirectX-Graphics-Samples (MIT), revision and attribution in NOTICE.
namespace ab {
inline asd_gc::Buffer oracle_blob(unsigned slot, const char* suffix) {
    const auto path = "ab-oracle/" + std::to_string(slot) + suffix;
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    const std::streamoff length = file.tellg();
    if (length < 32 || length > 1048576) throw std::runtime_error("AB invalid file " + path);
    asd_gc::Buffer bytes(static_cast<size_t>(length));
    file.seekg(0);
    if (!file.read(reinterpret_cast<char*>(bytes.data()), length))
        throw std::runtime_error("AB short read " + path);
    return bytes;
}

// Display.cpp 54, 294-322 and GraphicsCommon.cpp 165-187, 204-214, 230-249.
// Start with the zero-initialized descriptor from Case. Only RT0 is configured.
inline void present_state(D3D12_GRAPHICS_PIPELINE_STATE_DESC& g, bool premultiplied, bool srgb) {
    g.NodeMask = 1;
    g.SampleMask = UINT_MAX;
    g.SampleDesc = {1, 0};
    g.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    g.NumRenderTargets = 1;
    g.RTVFormats[0] = srgb ? DXGI_FORMAT_R8G8B8A8_UNORM_SRGB : DXGI_FORMAT_R10G10B10A2_UNORM;
    g.DSVFormat = DXGI_FORMAT_UNKNOWN;
    auto& raster = g.RasterizerState;
    raster.FillMode = D3D12_FILL_MODE_SOLID;
    raster.CullMode = D3D12_CULL_MODE_NONE;
    raster.FrontCounterClockwise = TRUE;
    raster.DepthClipEnable = TRUE;
    auto& depth = g.DepthStencilState;
    depth.DepthWriteMask = D3D12_DEPTH_WRITE_MASK_ZERO;
    depth.DepthFunc = D3D12_COMPARISON_FUNC_ALWAYS;
    depth.StencilReadMask = D3D12_DEFAULT_STENCIL_READ_MASK;
    depth.StencilWriteMask = D3D12_DEFAULT_STENCIL_WRITE_MASK;
    depth.FrontFace = {D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_KEEP, D3D12_STENCIL_OP_KEEP,
                       D3D12_COMPARISON_FUNC_ALWAYS};
    depth.BackFace = depth.FrontFace;
    auto& rt = g.BlendState.RenderTarget[0];
    rt.BlendEnable = premultiplied;
    rt.SrcBlend = premultiplied ? D3D12_BLEND_ONE : D3D12_BLEND_SRC_ALPHA;
    rt.DestBlend = rt.DestBlendAlpha = D3D12_BLEND_INV_SRC_ALPHA;
    rt.SrcBlendAlpha = D3D12_BLEND_ONE;
    rt.BlendOp = rt.BlendOpAlpha = D3D12_BLEND_OP_ADD;
    rt.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
}

inline void reference(unsigned route) {
    asd_gc::require(route <= 9, "AB route");
    auto app = c_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    require_ok("AB identity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
    require_ok("AB set", id->SetApplicationIdentity(&app, c_id));
    auto device = warp();
    const bool implicit = route == 9;
    const auto alternate = route == 6 ? runtime_root() : asd_gc::Buffer{};
    std::ofstream file;
    if (!implicit) {
        file.open("ab-reference.raw", std::ios::binary);
        asd_gc::require(file.good(), "AB open witness");
    }
    unsigned created = 0, failed = 0;
    for (unsigned i = 0; i < 24; ++i) {
        if (route >= 1 && route <= 5 && !((i + 1) & (1u << (route - 1)))) continue;
        if (route >= 6 && route <= 8 && i < 20) continue;
        Case item;
        item.compute = i < 20;
        if (!implicit) {
            item.root = route == 6 ? alternate : oracle_blob(item.compute ? i : 20, ".rs");
            if (!item.compute && route != 6)
                asd_gc::require(item.root == oracle_blob(i + 1, ".rs"), "AB VS/PS root mismatch");
            require_ok("AB root", device->CreateRootSignature(0, item.root.data(), item.root.size(),
                                                              IID_PPV_ARGS(&item.signature)));
        }
        ComPtr<ID3D12PipelineState> pso;
        HRESULT hr;
        if (item.compute) {
            item.cs = oracle_blob(i, ".bin");
            item.c.pRootSignature = item.signature.Get();
            item.c.CS = {item.cs.data(), item.cs.size()};
            item.c.NodeMask = 1;
            hr = device->CreateComputePipelineState(&item.c, IID_PPV_ARGS(&pso));
        } else {
            item.vs = oracle_blob(20, ".bin");
            item.ps = oracle_blob(i + 1, ".bin");
            item.g.pRootSignature = item.signature.Get();
            item.g.VS = {item.vs.data(), item.vs.size()};
            item.g.PS = {item.ps.data(), item.ps.size()};
            // BufferCopy and BlendUIHDR use premultiplied alpha. PresentSDR
            // and MagnifyPixels inherit the same state except for BlendDisable.
            present_state(item.g, i < 22 && route != 7, route == 8);
            hr = device->CreateGraphicsPipelineState(&item.g, IID_PPV_ARGS(&pso));
        }
        if (implicit) {
            const bool ok = SUCCEEDED(hr) && pso.Get() != nullptr;
            if (ok) ++created;
            else ++failed;
            std::printf("AB IMPLICIT index=%u hr=0x%08lX created=%u\n",
                        i, static_cast<unsigned long>(hr), ok ? 1u : 0u);
            continue;
        }
        require_ok("AB CreatePSO", hr);
        asd_gc::require(pso.Get() != nullptr, "AB missing PSO");
        asd_gc::Encoder encoder;
        if (item.compute) encoder.encode(item.c, item.root);
        else encoder.encode(item.g, item.root);
        const auto& body = encoder.body.data;
        const UINT size = asd_gc::narrow(body.size());
        file.write(reinterpret_cast<const char*>(&size), sizeof(size));
        file.write(reinterpret_cast<const char*>(body.data()), size);
        asd_gc::require(file.good(), "AB write witness");
        std::printf("AB WARP index=%u created=1\n", i);
    }
    if (implicit) {
        std::printf("AB IMPLICIT created=%u failed=%u\n", created, failed);
    } else {
        file.close();
        asd_gc::require(file.good(), "AB close witness");
    }
}
} // namespace ab
