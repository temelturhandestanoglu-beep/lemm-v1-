#include "../third_party/mochizuki/windows/src/core/nr_legacy_model.hpp"
#include <cassert>
#include <iostream>

int main(int argc, char** argv) {
    assert(argc == 2);
    namespace fs = std::filesystem;
    const fs::path data = argv[1], legacy = data / "legacy104";
    const auto write = [](const fs::path& p, const std::string& bytes) {
        fs::create_directories(p.parent_path()); std::ofstream f(p, std::ios::binary); f << bytes;
    };
    fs::create_directories(legacy / "aco/experimental/shaders/temporal");
    fs::create_directories(legacy / "aco/experimental/records");
    write(legacy / "aco/experimental/shaders/fixed-attention.txt", "1\n");
    write(legacy / "experimental/dlssnr-small-experimental.sha256",
          nr::experimental::sha256_hex(reinterpret_cast<const uint8_t*>("old experimental"), 16));
    write(data / "dlssnr-small-experimental.bin", "old experimental");
    write(data / "CC_SMALL_FP8_OPTIMIZED.bin", "different new model");
    auto x = nr::legacy::prepare(data, nr::legacy::kExperimental, true, true);
    assert(x.pack == data / "dlssnr-small-experimental.bin");
    assert(x.shaders == legacy / "aco/experimental/shaders");
    assert(x.records == legacy / "aco/experimental");
    assert(x.build.empty());
    bool refused = false;
    try { (void)nr::legacy::prepare(data, nr::legacy::kExperimental, false, true); }
    catch (const std::runtime_error&) { refused = true; }
    assert(refused); // no legacy gfx11 binary exists; never alias the new model
    write(legacy / "dlssnr-small-experimental.bin", "wrong selected pack");
    refused = false;
    try { (void)nr::legacy::prepare(data, nr::legacy::kExperimental, true, true); }
    catch (const std::runtime_error&) { refused = true; }
    assert(refused); // a corrupt selected file cannot fall through to top-level
    fs::create_directories(legacy / "aco/int4/records");
    fs::create_directories(legacy / "int4/shaders/temporal");
    fs::create_directories(legacy / "int4/vit");
    write(legacy / "int4/settings.txt", "NR_HS_FOLD=1.785119\nNR_HS_ROUTE=1+2+67\n");
    write(data / "dlssnr.bin", "old original");
    write(data / "dlssnr-int4.bin", "old int4");
    write(data / "CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin", "different optimized int4");
    auto i = nr::legacy::prepare(data, nr::legacy::kInt4, true, true);
    assert(i.pack == data / "dlssnr.bin");
    assert(i.build.at("NR_I4_WEIGHTS") == (data / "dlssnr-int4.bin").string());
    assert(i.build.at("NR_HS_FOLD") == "1.785119");
    assert(i.build.at("NR_HS_ROUTE") == "1+2+67");
    assert(!i.build.count("NR_SWI4_ROT"));
    assert(i.records == legacy / "aco/int4");
    refused = false;
    try { (void)nr::legacy::prepare(data, nr::legacy::kInt4, true, false); }
    catch (const std::runtime_error&) { refused = true; }
    assert(refused);
    std::cout << "PASS legacy topology selection, original weights, INT4 fold policy and explicit capability gates\n";
}
