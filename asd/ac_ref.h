#pragma once
// AC. Independent, capture-only WARP matrix, using the MiniEngine states in ab_ref.h.
// The two blend settings are forced for every program. The third format is a control.
namespace ac {
inline void reference(unsigned route) {
    asd_gc::require(route <= 6, "AC route");
    auto app = c_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    require_ok("AC identity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
    require_ok("AC set", id->SetApplicationIdentity(&app, c_id));
    auto device = warp();
    const auto runtime = ab::runtime_root();
    const auto embedded = ab::oracle_blob(20, ".rs");
    const auto vertex = ab::oracle_blob(20, ".bin");
    std::ofstream file("ac-reference.raw", std::ios::binary);
    asd_gc::require(file.good() && runtime != embedded, "AC opening or profiles");
    for (unsigned slot = 0; slot < 48; ++slot) {
        if (route && !((slot + 1u) & (1u << (route - 1u)))) continue;
        const unsigned pixel = 21u + slot % 4;
        const bool blend = (slot & 4) != 0;
        const bool engine = (slot & 8) != 0;
        const auto& root = engine ? runtime : embedded;
        const auto ps = ab::oracle_blob(pixel, ".bin");
        asd_gc::require(embedded == ab::oracle_blob(pixel, ".rs"), "AC inconsistent root");
        ComPtr<ID3D12RootSignature> signature;
        require_ok("AC root", device->CreateRootSignature(1, root.data(), root.size(),
                                                          IID_PPV_ARGS(&signature)));
        D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
        g.pRootSignature = signature.Get();
        g.VS = {vertex.data(), vertex.size()};
        g.PS = {ps.data(), ps.size()};
        ab::present_state(g, blend, slot / 16 == 1);
        if (slot >= 32) g.RTVFormats[0] = DXGI_FORMAT_R8G8B8A8_UNORM;
        ComPtr<ID3D12PipelineState> pso;
        require_ok("AC CreatePSO", device->CreateGraphicsPipelineState(&g, IID_PPV_ARGS(&pso)));
        asd_gc::require(pso.Get() != nullptr, "AC missing PSO");
        asd_gc::Encoder encoder;
        encoder.encode(g, root);
        const auto& body = encoder.body.data;
        asd_gc::require(body.size() == 616, "AC payload");
        file.write(reinterpret_cast<const char*>(body.data()), body.size());
        std::printf("AC WARP slot=%u created=1\n", slot);
    }
    file.close();
    asd_gc::require(file.good(), "AC close witness");
}
} // namespace ac
