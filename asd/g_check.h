#pragma once
// Read only our sixteen locally built SM 6.0 stages and one incompatible probe.
int g_check(const fs::path& dll) {
    EReflect reflect(dll);
    auto incompatible=load_shader_blob("g-bad.bin");
    int accepted=0,rejected=0;
    for (int i=0;i<8;++i) {
        auto vs=load_shader_blob("d-vs"+std::to_string(i)+".bin");
        for (int j=0;j<8;++j) {
            auto ps=load_shader_blob("d-ps"+std::to_string(j)+".bin");
            reflect.validatePair(vs,ps);
            std::printf("G LINK ");
            for (auto b:asd_gc::key(vs)) std::printf("%02x",unsigned(b));
            std::printf(" ");
            for (auto b:asd_gc::key(ps)) std::printf("%02x",unsigned(b));
            std::printf("\n");
            ++accepted;
        }
        try { reflect.validatePair(vs,incompatible); }
        catch (const std::runtime_error& e) {
            if (std::string(e.what()).find("varying semantic mismatch")==std::string::npos) throw;
            std::printf("G REJECT abnormal_input=%d reason=%s\n",i,e.what());
            ++rejected;
            continue;
        }
        throw std::runtime_error("G incompatible semantic accepted");
    }
    std::printf("G PAIRS compatible=%d rejected=%d\n",accepted,rejected);
    return 0;
}
