#pragma once
// Read only U's private batch of rootless DXIL. No ID, file names or
// reference counts from the shader producer enter E's reflection rule.
int u_roots(const fs::path& dll) {
    std::ifstream in("u-reflect.in",std::ios::binary|std::ios::ate);
    const std::streamoff bytes = in.tellg();
    asd_gc::require(bytes >= 4 && bytes <= 16*1024*1024,"U input size");
    asd_gc::Buffer input(static_cast<size_t>(bytes));
    in.seekg(0);
    if (!in.read(reinterpret_cast<char*>(input.data()),bytes)) throw std::runtime_error("U short read");
    asd_gc::Cursor read{input};
    const auto total=read.get<UINT>();
    asd_gc::require(total>=1 && total<=96,"U root count");
    EReflect reflect(dll);
    auto stage=[&](char kind) {
        const auto size=read.get<UINT>();
        asd_gc::require(size>0 && size<=1048576,"U shader size");
        auto view=read.take(size);
        return reflect.read(asd_gc::Buffer(view.begin(),view.end()),kind);
    };
    asd_gc::Writer out;
    for (UINT i=0;i<total;++i) {
        const auto count=read.get<UINT>();
        asd_gc::require(count==1 || count==2,"U stages");
        std::vector<EStage> stages;
        if (count==1) stages.push_back({D3D12_SHADER_VISIBILITY_ALL,stage('c')});
        else {
            const auto vertex=stage('v');
            stages.push_back({D3D12_SHADER_VISIBILITY_PIXEL,stage('p')});
            stages.push_back({D3D12_SHADER_VISIBILITY_VERTEX,vertex});
        }
        auto root=e_serialize(count==1,true,stages);
        out.put(static_cast<UINT>(root.size()));
        out.append(root);
    }
    asd_gc::require(read.rest.empty() && !fs::exists("u-reflect.out"),"U unexpected input/output");
    std::ofstream f("u-reflect.out",std::ios::binary);
    f.write(reinterpret_cast<const char*>(out.data.data()),out.data.size());
    f.close();
    if (!f) throw std::runtime_error("U root output");
    std::printf("U ROOTS count=%u\n",total);
    return 0;
}
