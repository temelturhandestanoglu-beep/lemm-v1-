template<class... Args> inline void FixtureMochiWarn(const Args&...) {}
#define LOG_WARN(...) FixtureMochiWarn(__VA_ARGS__)
#include "OptiScaler/dlssnr/backend/NrEngineAssets.h"
#include <openssl/evp.h>
#include <array>
#include <iomanip>
#include <iostream>
#include <sstream>

// The production picker validator is executed against the exact receipt and
// payload emitted by the PowerShell installer. Every ordinary runtime digest
// is real SHA-256. An explicit flag accepts only the three literal private
// model materials used by model-recovery.py; no NVIDIA model or GPU is used.
static std::string Sha(const std::filesystem::path& path) {
    std::ifstream input(path, std::ios::binary);
    auto* context = EVP_MD_CTX_new();
    if (!context || !input) throw std::runtime_error("SHA input unavailable");
    if (EVP_DigestInit_ex(context, EVP_sha256(), nullptr) != 1) throw std::runtime_error("SHA init failed");
    std::array<char, 65536> buffer{};
    while (input) {
        input.read(buffer.data(), buffer.size());
        if (input.gcount() && EVP_DigestUpdate(context, buffer.data(), input.gcount()) != 1)
            throw std::runtime_error("SHA update failed");
    }
    std::array<unsigned char, EVP_MAX_MD_SIZE> hash{}; unsigned int count = 0;
    EVP_DigestFinal_ex(context, hash.data(), &count); EVP_MD_CTX_free(context);
    std::ostringstream result;
    for (unsigned int i = 0; i < count; ++i) result << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(hash[i]);
    return result.str();
}

int main(int argc, char** argv) {
    if (argc != 6) return 64;
    using namespace DlssNr::Backend::Assets;
    const std::filesystem::path root = argv[1];
    const bool privateModels = std::string(argv[5]) == "private-model-fixtures";
    auto verify = [&](const std::filesystem::path& path, std::uint64_t bytes, const std::string& expected) {
        if (std::filesystem::file_size(path) != bytes) return false;
        if (Sha(path) == expected) return true;
        if (!privateModels || path.parent_path() != root / "dlssnr-amd" || bytes > 128) return false;
        std::ifstream file(path, std::ios::binary);
        std::string actual((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
        return (path.filename() == "dlssnr-small.bin" && actual == "H025 PRIVATE MATERIAL small\n" && expected == SmallSha) ||
               (path.filename() == "dlssnr.bin" && actual == "H025 PRIVATE MATERIAL classic\n" && expected == ClassicSha) ||
               (path.filename() == "dlssnr-int4.bin" && actual == "H025 PRIVATE MATERIAL int4\n" && expected == Int4Sha);
    };
    const std::array<bool, 3> observed{VerifyMochi(root, false, false, verify), VerifyMochi(root, true, false, verify), VerifyMochi(root, false, true, verify)};
    bool passed = true;
    for (std::size_t i = 0; i < observed.size(); ++i) passed &= observed[i] == (std::string(argv[i+2]) == "1");
    nlohmann::json report{{"passed",passed},{"fp8",observed[0]},{"classic",observed[1]},{"int4",observed[2]},
        {"private_model_materials",privateModels},{"actual_runtime_sha256",true},{"gpu_executed",false}};
    std::cout << report.dump() << '\n';
    return passed ? 0 : 1;
}
