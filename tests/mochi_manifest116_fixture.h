#pragma once
#include <filesystem>
#include <fstream>
#include <map>
#include <mutex>
#include <string>
#include <string_view>
#include <vector>
#include <openssl/sha.h>

namespace Manifest116 {
inline std::mutex logMutex;
inline std::map<std::string, unsigned> logs;
inline bool formatCorrect = true;
inline void Warn(const char* format, std::string_view reason, std::string_view found)
{
    std::lock_guard lock(logMutex);
    formatCorrect &= std::string(format) == "Mochizuki bildirimi reddedildi: {} (bulunan: {})";
    (void)found;
    ++logs[std::string(reason)];
}
inline std::string Hash(const std::string& bytes)
{
    unsigned char digest[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(bytes.data()), bytes.size(), digest);
    static constexpr char hex[] = "0123456789abcdef";
    std::string result;
    for (auto c : digest) { result += hex[c >> 4]; result += hex[c & 15]; }
    return result;
}
inline std::string ReadBytes(const std::filesystem::path& path)
{
    std::ifstream file(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(file), {}};
}
inline void Write(const std::filesystem::path& path, const std::string& bytes)
{
    std::filesystem::create_directories(path.parent_path());
    std::ofstream file(path, std::ios::binary); file << bytes;
    if (!file.good()) throw std::runtime_error("fixture write failed");
}
struct HashVerifier {
    bool operator()(const std::filesystem::path& path, std::uint64_t bytes, const std::string& sha) const
    { return std::filesystem::file_size(path) == bytes && Hash(ReadBytes(path)) == sha; }
};
}
#define LOG_WARN(...) ::Manifest116::Warn(__VA_ARGS__)
#include "OptiScaler/dlssnr/backend/NrEngineAssets.h"

namespace Manifest116 {
namespace Assets = DlssNr::Backend::Assets;
struct Fixture {
    std::filesystem::path root;
    Assets::ModelSelection selection;
    nlohmann::json manifest;
    explicit Fixture(std::filesystem::path path) : root(std::move(path))
    {
        const std::string runtime = "controlled runtime bytes", weight = "controlled model bytes";
        Write(root / "MochizukiNrRuntime.dll", runtime);
        Write(root / "dlssnr-amd/test-model.bin", weight);
        selection.valid = true;
        selection.shaderMask = 0; // This unit isolates receipt admission; the old asset suite covers real model masks.
        selection.weights.push_back({"dlssnr-amd/test-model.bin", Hash(weight)});
        manifest = {{"schema",1},{"release","H024"},{"product_version","1.1.6"},
                    {"runtime_files", nlohmann::json::array({{{"path","MochizukiNrRuntime.dll"},
                       {"bytes",runtime.size()},{"sha256",Hash(runtime)}}})},
                    {"model_files", nlohmann::json::array({{{"path","dlssnr-amd/test-model.bin"},
                       {"bytes",weight.size()},{"sha256",Hash(weight)}}})}};
    }
    void Save() const { Write(root / Assets::ManifestPath, manifest.dump()); }
    bool Verify() const { return Assets::VerifyMochi(root, root, selection, HashVerifier{}); }
};
bool PeerVerify(const std::filesystem::path&, const Assets::ModelSelection&);
}
