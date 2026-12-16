#pragma once
// AD. The native side receives only the original program order and bytecode.
// Build all roots from independent descriptions of the fixed MiniEngine revision.
namespace ad {
inline void translate() {
    auto bytes = convert(ab::oracle_blob(0, ".input"));
    std::ofstream out("ad-output.rs", std::ios::binary);
    out.write(reinterpret_cast<const char*>(bytes.data()), bytes.size());
    out.close();
    asd_gc::require(out.good(), "AD conversion output");
    std::printf("AD converted bytes=%zu device=0\n", bytes.size());
}

inline void capture(unsigned route) {
    asd_gc::require(route <= 5, "AD route");
    auto app = c_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    require_ok("AD identity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
    require_ok("AD set", id->SetApplicationIdentity(&app, c_id));
    auto device = warp();
    std::ofstream out("ad-reference.raw", std::ios::binary);
    asd_gc::require(out.good(), "AD witness open");
    for (unsigned i = 0; i < 24; ++i) {
        if (route && !((i+1) & (1u << (route-1)))) continue;
        const auto root = i < 20 ? engine_root(i) : ab::runtime_root();
        ComPtr<ID3D12RootSignature> sig;
        require_ok("AD root",device->CreateRootSignature(1,root.data(),root.size(),IID_PPV_ARGS(&sig)));
        asd_gc::Encoder encoder;
        ComPtr<ID3D12PipelineState> pso;
        if (i < 20) {
            auto cs = ab::oracle_blob(i,".ad");
            D3D12_COMPUTE_PIPELINE_STATE_DESC d{};
            d.NodeMask = 1;
            d.pRootSignature = sig.Get();
            d.CS = {cs.data(),cs.size()};
            require_ok("AD compute",device->CreateComputePipelineState(&d,IID_PPV_ARGS(&pso)));
            encoder.encode(d,root);
        } else {
            auto vs = ab::oracle_blob(20,".ad");
            auto ps = ab::oracle_blob(i+1,".ad");
            D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
            g.pRootSignature = sig.Get();
            g.VS = {vs.data(),vs.size()};
            g.PS = {ps.data(),ps.size()};
            ab::present_state(g, i < 22, false);
            require_ok("AD graphics",device->CreateGraphicsPipelineState(&g,IID_PPV_ARGS(&pso)));
            encoder.encode(g,root);
        }
        asd_gc::require(pso.Get()!=nullptr, "AD null PSO");
        const auto& body = encoder.body.data;
        asd_gc::require(body.size() == (i<20 ? 48u : 616u), "AD descriptor");
        out.write(reinterpret_cast<const char*>(body.data()),body.size());
        std::printf("AD WARP slot=%u created=1\n",i);
    }
    out.close();
    asd_gc::require(out.good(), "AD witness close");
}
} // namespace ad
