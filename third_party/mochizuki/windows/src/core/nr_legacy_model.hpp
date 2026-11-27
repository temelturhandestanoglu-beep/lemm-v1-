#pragma once
// Lemmylevni's two named legacy networks. Only their pinned data differs: both
// run through the v0.1.0 planner and Vulkan graph, never an older runtime.
#include "nr_build_cfg.hpp"
#include "nr_model_identity.hpp"
#include "nr_model_paths.hpp"
#include <atomic>
#include <mutex>

namespace nr::legacy {
inline constexpr int kExperimental = 4, kInt4 = 5;
inline bool selected(int value) { return value == kExperimental || value == kInt4; }
struct Model {
    std::filesystem::path pack, shaders, records, root;
    std::map<std::string, std::string> build;
};
inline bool entry_exists(const std::filesystem::path& p) {
    std::error_code ec;
    const auto status = std::filesystem::symlink_status(p, ec);
    return std::filesystem::exists(status) || (ec && ec != std::errc::no_such_file_or_directory);
}
inline std::filesystem::path old_file(const std::filesystem::path& data, const char* name) {
    const auto p = data / "legacy104" / name;
    return entry_exists(p) ? p : data / name;
}
inline std::vector<uint8_t> read(const std::filesystem::path& path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) throw std::runtime_error("legacy model data cannot be read: " + path.string());
    const auto bytes = f.tellg();
    if (bytes < 0 || uint64_t(bytes) > (4ull << 30))
        throw std::runtime_error("legacy model data has an invalid size: " + path.string());
    std::vector<uint8_t> result(static_cast<size_t>(bytes));
    f.seekg(0);
    if (!result.empty() && !f.read(reinterpret_cast<char*>(result.data()), std::streamsize(result.size())))
        throw std::runtime_error("legacy model data cannot be read completely: " + path.string());
    return result;
}
inline std::filesystem::path base(const std::filesystem::path& data, bool small_model) {
    const auto local = model_paths::base(data / "legacy104", small_model);
    return entry_exists(local) ? local : model_paths::base(data, small_model);
}
inline std::filesystem::path experimental_pack(const std::filesystem::path& data) {
    static std::mutex mutex;
    const std::lock_guard<std::mutex> lock(mutex);
    const auto root = data / "legacy104";
    const auto checksum = read(root / "experimental/dlssnr-small-experimental.sha256");
    const auto expected = experimental::expected_hash(checksum);
    if (expected.size() != 64) throw std::runtime_error("legacy Experimental checksum is invalid");
    const auto validate = [&](const std::filesystem::path& path) {
        identity::FilePin pin(path);
        if (pin.sha256() != expected)
            throw std::runtime_error("selected legacy Experimental weights do not match their pinned SHA-256: " + path.string());
    };
    const auto existing = old_file(data, "dlssnr-small-experimental.bin");
    if (entry_exists(existing)) { validate(existing); return existing; }

    // The same user-owned small pack remains pinned while the delta is applied.
    const auto input = base(data, true);
    identity::FilePin input_pin(input);
    if (input_pin.sha256().empty()) throw std::runtime_error("legacy Experimental base weights are unreadable");
    auto pack = read(input);
    const auto delta = read(root / "experimental/dlssnr-small-experimental.delta");
    const auto bad = experimental::apply(pack, delta);
    if (!bad.empty()) throw std::runtime_error("legacy Experimental weight delta: " + bad);
    if (experimental::sha256_hex(pack.data(), pack.size()) != expected)
        throw std::runtime_error("legacy Experimental requires the original 310.9.16 small weights");

    // Own the staging directory exclusively; never truncate another publisher's
    // temporary file or replace an already selected model on a failed write.
    static std::atomic<uint64_t> serial{0};
    std::filesystem::path staging;
    std::error_code ec;
    for (unsigned attempt = 0; attempt != 128; ++attempt) {
        staging = root / (".experimental-publish-" + std::to_string(serial.fetch_add(1)));
        if (std::filesystem::create_directory(staging, ec)) break;
        if (attempt == 127) throw std::runtime_error("legacy Experimental cannot create a staging directory");
        ec.clear();
    }
    struct Cleanup { std::filesystem::path p; ~Cleanup() { std::error_code ignored; std::filesystem::remove_all(p, ignored); } } cleanup{staging};
    const auto temporary = staging / "model.bin", destination = root / "dlssnr-small-experimental.bin";
    {
        std::ofstream f(temporary, std::ios::binary | std::ios::trunc);
        if (!f || !f.write(reinterpret_cast<const char*>(pack.data()), std::streamsize(pack.size())) || !f.flush())
            throw std::runtime_error("legacy Experimental weights could not be written");
    }
    // Windows rename refuses an existing destination. On POSIX create_hard_link
    // gives the same no-replace publication rule used by this fixture.
#ifdef _WIN32
    std::filesystem::rename(temporary, destination, ec);
#else
    std::filesystem::create_hard_link(temporary, destination, ec);
#endif
    if (ec && !entry_exists(destination)) throw std::runtime_error("legacy Experimental weights could not be published");
    validate(destination);
    return destination;
}
inline Model prepare(const std::filesystem::path& data, int value, bool rdna4, bool aco_enabled) {
    if (!selected(value)) throw std::invalid_argument("not a Lemmylevni legacy model");
    if (!rdna4) throw std::runtime_error("legacy Experimental / INT4 has no pinned RDNA3 network");
    if (!aco_enabled) throw std::runtime_error("legacy Experimental / INT4 requires ACO and pipeline binaries");
    Model result;
    result.root = data / "legacy104";
    result.records = result.root / "aco" / (value == kExperimental ? "experimental" : "int4");
    result.shaders = value == kExperimental ? result.records / "shaders" : result.root / "int4/shaders";
    if (!std::filesystem::is_directory(result.records / "records") ||
        !std::filesystem::is_directory(result.shaders / "temporal"))
        throw std::runtime_error("legacy network shaders or records are missing: " + result.root.string());
    if (value == kExperimental) {
        if (!std::filesystem::is_regular_file(result.shaders / "fixed-attention.txt") ||
            entry_exists(result.shaders / "vit-tail.txt"))
            throw std::runtime_error("legacy Experimental requires its original fixed-attention graph without the new ViT tail");
        result.pack = experimental_pack(data);
    } else {
        const auto tables = result.root / "int4";
        result.pack = base(data, false);
        const auto auxiliary = old_file(data, "dlssnr-int4.bin");
        if (!std::filesystem::is_directory(tables / "vit") || !std::filesystem::is_regular_file(auxiliary))
            throw std::runtime_error("legacy INT4 quantisers or original INT4 weights are missing");
        result.build["NR_I4_DIR"] = (tables / "vit").string();
        if (std::filesystem::is_directory(tables / "swin")) result.build["NR_SWI4_DIR"] = (tables / "swin").string();
        result.build["NR_I4_WEIGHTS"] = auxiliary.string();
        const auto settings = read(tables / "settings.txt");
        int4_settings(std::string(settings.begin(), settings.end()), result.build);
        std::error_code ec;
        std::filesystem::create_directories(tables / "pipeline-binaries", ec);
        if (!ec) result.build["NR_I4_CACHE"] = (tables / "pipeline-binaries").string();
    }
    if (!std::filesystem::is_regular_file(result.pack))
        throw std::runtime_error("selected legacy base weights are missing: " + result.pack.string());
    return result;
}
} // namespace nr::legacy
