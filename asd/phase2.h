#pragma once
// Included inside lab.cpp's anonymous namespace. All data originate in extended.py.
constexpr GUID lab_id = {0x46ba39ad,0x8652,0x4c0c,{0x89,0xe2,0xee,0x46,0x98,0x80,0x94,0xca}};

D3D12_APPLICATION_DESC lab_desc() {
    D3D12_APPLICATION_DESC app{};
    app.pExeFilename = L"lab.exe";
    app.pName = L"LemmylevniASD";
    app.pEngineName = L"Lab";
    app.Version.Version = app.EngineVersion.Version = 0x0001000000000000ULL;
    return app;
}

asd_gc::Buffer gc_wire(const Case& item) {
    asd_gc::Encoder writer;
    if (item.compute) writer.encode(item.c, item.root);
    else writer.encode(item.g, item.root);
    return std::move(writer.db.data);
}

int phase2(const std::string& mode, const fs::path& path) {
    constexpr int per_stage = 64;
    if (mode == "parser") {
        Case c, g;
        make_extended(c, true, 0, nullptr);
        make_extended(g, false, 31, nullptr);
        stream_selftest(c, g);
        return 0;
    }
    const bool mixed = mode == "mixed" || mode == "reversed";
    bool capture = mode == "empty" || mode == "native" || mode == "stream-warp" ||
                   mode == "ref-gc" || mode == "ref-s" || mixed;
    bool store = mode == "api" || mode == "gc" || mode == "stream" || mode == "changed";
    if ((!capture && !store) || store == path.empty()) throw std::runtime_error("invalid phase2 arguments");
    auto app = lab_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    ComPtr<ID3D12Device2> device;
    ComPtr<ID3D12StateObjectDatabase> db;
    if (capture) {
        require_ok("D3D12ApplicationIdentity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
        require_ok("SetApplicationIdentity", id->SetApplicationIdentity(&app, lab_id));
        std::puts("SetApplicationIdentity before device succeeded");
        device = warp();
    } else {
        db = open_db(path, true);
        ComPtr<ID3D12StateObjectDatabase1> ext;
        require_ok("Database1", db.As(&ext));
        require_ok("SetApplicationDesc1", ext->SetApplicationDesc1(&app, lab_id));
    }
    const int total = mode == "empty" ? 0 : per_stage * 2;
    int ok = 0, calls = 0;
    for (int n = 0; n < total; ++n) {
        try {
            const bool cs = n < per_stage;
            const int index = n % per_stage;
            const unsigned variant = static_cast<unsigned>(index) & 7;
            const auto key = std::string(cs ? "C" : "G") + std::to_string(index);
            Case item;
            // Negative control: same cardinality, replace exactly one CS and its root.
            if (mode == "changed" && n == 0) make_case(item, true, 0, false, nullptr);
            else make_extended(item, cs, index, mode == "native" ? device.Get() : nullptr);
            auto submit = [&](const auto& desc, Bytes root) {
                Stream stream(root);
                stream.fill(desc);
                require_ok("StorePipelineStateDesc", stream.store(db.Get(), key));
                ++calls;
            };
            auto submit_stream = [&](const D3D12_PIPELINE_STATE_STREAM_DESC& desc) {
                if (store) {
                    require_ok("Store stream", db->StorePipelineStateDesc(key.data(), static_cast<UINT>(key.size()), 1, &desc));
                } else {
                    ComPtr<ID3D12PipelineState> pso;
                    require_ok("Create stream", device->CreatePipelineState(&desc, IID_PPV_ARGS(&pso)));
                }
                ++calls;
            };
            if (mode == "api" || mode == "changed") {
                if (cs) submit(item.c, item.root);
                else submit(item.g, item.root);
            } else if (mode == "gc") {
                gc_roundtrip(item, nullptr, submit, submit);
            } else if (mode == "stream" || mode == "stream-warp") {
                stream_roundtrip(item, device.Get(), variant, submit_stream);
            } else if (mode == "native") {
                ComPtr<ID3D12PipelineState> pso;
                require_ok("Create typed", cs ? device->CreateComputePipelineState(&item.c, IID_PPV_ARGS(&pso))
                                              : device->CreateGraphicsPipelineState(&item.g, IID_PPV_ARGS(&pso)));
                ++calls;
            } else {
                if (mode == "reversed") {
                    upstream_create(device.Get(), asd_stream::encode(item, variant));
                    ++calls;
                }
                if (mode == "ref-gc" || mixed) {
                    upstream_create(device.Get(), gc_wire(item));
                    ++calls;
                }
                if (mode == "ref-s" || mode == "mixed") {
                    upstream_create(device.Get(), asd_stream::encode(item, variant));
                    ++calls;
                }
            }
            ++ok;
        } catch (const std::exception& e) {
            std::printf("P2 CASE ERROR %s n=%d %s\n", mode.c_str(), n, e.what());
        }
    }
    std::printf("P2 RUN %s expected=%d completed=%d calls=%d rejected=%d\n", mode.c_str(), total, ok, calls, total-ok);
    return ok == total && calls == (mixed ? 2 : 1) * total ? 0 : 1;
}
