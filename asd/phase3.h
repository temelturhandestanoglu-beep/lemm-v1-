#pragma once
// Fixed shader bytes, variable graphics state. Two disjoint synthetic profiles.
constexpr GUID c_id = {0x10ee162c,0x3c8b,0x477e,{0x9a,0x53,0x54,0x8b,0x48,0x76,0xba,0xd5}};
inline D3D12_APPLICATION_DESC c_desc() {
    D3D12_APPLICATION_DESC app{};
    app.pExeFilename = L"lab.exe";
    app.pName = L"LemmylevniASD";
    app.pEngineName = L"Lab";
    app.Version.Version = app.EngineVersion.Version = 0x0001000000000000ULL;
    return app;
}

// Four of sixteen states per pair. The low two bits vary independently.
// The upper bits are deliberately unknown to the one-state baseline.
inline bool c_choose(const std::string& set, unsigned pair, unsigned perm) {
    const unsigned category = ((perm >> 2) + 4 - (pair + 3 * (perm & 3u)) % 4) % 4;
    if (set == "full") return true;
    if (set == "single") return perm == 0;
    // A controlled, optional hint: which blend/target combinations the renderer
    // allows per pair. Independent of the sample/depth bits and not inferred from bytecode.
    if (set == "hint") return (((perm >> 2) ^ perm ^ pair) & 1u) == 0;
    if (set == "a") return category == 0;
    if (set == "b") return category == 1;
    if (set == "partial") return category == 0 && (perm & 2u) == 0;
    // N: select equal counts without consulting the A/B route categories.
    if (set == "n-cluster32") return pair < 2;
    if (set == "n-cluster64") return pair < 4;
    if (set == "n-cluster96") return pair < 6;
    if (set == "n-spread32") return perm < 4;
    if (set == "n-spread64") return perm < 8;
    if (set == "n-spread96") return perm < 12;
    // Preserve state zero on all pairs. Finish as many complete pairs as
    // possible and spread the last 16 slots across the remaining pairs.
    if (set=="n-keep32" || set=="n-keep64" || set=="n-keep96") {
        const unsigned k=set=="n-keep32" ? 1u : set=="n-keep64" ? 3u : 5u;
        return pair<k || (8u-k)*perm+(pair-k)<16u;
    }
    throw std::runtime_error("unrecognized C set");
}

int c_write(const std::string& set, const fs::path& path) {
    auto db = open_db(path, true);
    ComPtr<ID3D12StateObjectDatabase1> ext;
    require_ok("Database1", db.As(&ext));
    auto app = c_desc();
    require_ok("SetApplicationDesc1", ext->SetApplicationDesc1(&app, c_id));
    unsigned stored = 0;
    const bool compute = set == "compute";
    for (int i=0; i < (compute ? 64 : 128); ++i) {
        int pair = i / 16;
        unsigned perm = i % 16;
        if (!compute && !c_choose(set, pair, perm)) continue;
        Case c;
        if (compute) make_extended(c, true, i, nullptr);
        else make_state(c, pair, perm, nullptr);
        Stream stream(c.root);
        if (compute) stream.fill(c.c);
        else stream.fill(c.g);
        require_ok("StorePipelineStateDesc", stream.store(db.Get(), std::string(compute?"C":"G")+std::to_string(i)));
        ++stored;
    }
    std::printf("C WRITE set=%s stored=%u\n", set.c_str(), stored);
    return 0;
}

#ifdef LAB_PROBE
int c_probe(const std::string& mode, const fs::path& path, std::uint64_t abi) {
    ComPtr<ID3D12ApplicationIdentity> id;
    auto app = c_desc();
    require_ok("D3D12ApplicationIdentity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&id)));
    require_ok("SetApplicationIdentity", id->SetApplicationIdentity(&app, c_id));
    return kit_device(path, "AMD_NAVI48:gfx1201", mode == "warp", abi);
}
#endif
