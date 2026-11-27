#pragma once
#include <json.hpp>
#include "NrMochiShaderFiles.h"
#include "NrAssetModelSelection.h"
#include <filesystem>
#include <fstream>
#include <map>
#include <string>
#include <stdexcept>
#include <vector>
#include <cstdint>
#ifdef _WIN32
#include <windows.h>
#endif
namespace DlssNr::Backend::Assets
{
inline constexpr const char* SmallSha = "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33";
inline constexpr const char* ClassicSha = "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd";
inline constexpr const char* Int4Sha = "22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c";
struct Pin { std::string path, sha256; std::uint64_t bytes = 0; };
inline std::string Lower(std::string value)
{ for (auto& c : value) if(c >= 'A' && c <= 'Z') c += 'a'-'A'; return value; }
inline std::filesystem::path Relative(const std::string& name)
{
    if (name.empty() || name.find_first_of("\\:") != name.npos || name.front() == '/' || name.back() == '/')
        throw std::runtime_error("invalid asset relative path");
    for (const unsigned char c : name) if (c < 32 || c == 127) throw std::runtime_error("invalid asset path character");
    const auto path = std::filesystem::path(std::u8string(name.begin(), name.end()));
    if (path.is_absolute()) throw std::runtime_error("absolute asset path");
    for (const auto& part : path) if (part == "." || part == ".." || part.empty()) throw std::runtime_error("asset path traversal");
    if (name.find("//") != name.npos) throw std::runtime_error("empty asset path component");
    return path;
}
inline std::map<std::string, Pin> Pins(const nlohmann::json& rows)
{
    if (!rows.is_array() || rows.size() > 4096) throw std::runtime_error("invalid asset list");
    std::map<std::string, Pin> result;
    for (const auto& row : rows)
    {
        Pin pin {row.at("path").get<std::string>(), Lower(row.at("sha256").get<std::string>()), 0};
        Relative(pin.path);
        const auto& size = row.at("bytes");
        if (!size.is_number_integer() || (!size.is_number_unsigned() && size.get<std::int64_t>() <= 0)) throw std::runtime_error("invalid asset bytes");
        pin.bytes = size.get<std::uint64_t>();
        if (!pin.bytes || pin.bytes > (1ull << 40) || pin.sha256.size() != 64 || pin.sha256.find_first_not_of("0123456789abcdef") != pin.sha256.npos)
            throw std::runtime_error("invalid asset pin");
        if (!result.emplace(Lower(pin.path), pin).second) throw std::runtime_error("duplicate asset path");
    }
    return result;
}
inline nlohmann::json Read(const std::filesystem::path& file)
{
    const auto bytes = std::filesystem::file_size(file);
    if (!bytes || bytes > 2 * 1024 * 1024) throw std::runtime_error("invalid local asset manifest size");
    std::ifstream stream(file, std::ios::binary);
    std::string text(static_cast<size_t>(bytes), '\0');
    if (!stream.read(text.data(), static_cast<std::streamsize>(bytes))) throw std::runtime_error("asset manifest read failed");
    return nlohmann::json::parse(text);
}
// The picker hashes payloads on explicit validation. Receipt availability flags are ignored.
template<class Verify>
bool VerifyMochi(const std::filesystem::path& moduleRoot, const std::filesystem::path& dataRoot,
                 const ModelSelection& selection, Verify verify)
{
    try
    {
        const auto plain = [](const std::filesystem::path& path)
        {
#ifdef _WIN32
            const auto attributes = GetFileAttributesW(path.c_str());
            return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_REPARSE_POINT);
#else
            const auto status = std::filesystem::symlink_status(path);
            return std::filesystem::exists(status) && !std::filesystem::is_symlink(status);
#endif
        };
        const auto plainRelative = [&](const std::filesystem::path& root, const std::filesystem::path& relative)
        {
            auto path = root;
            for (const auto& part : relative)
            {
                path /= part;
                if (!plain(path)) return false;
            }
            return true;
        };
        const auto rootReady = [](const std::filesystem::path& root)
        {
            // Approved installation roots can be reached through library junctions.
            // Reparse rejection applies to the owned relative payload paths below.
            return !root.empty() && root.is_absolute() && std::filesystem::is_directory(root);
        };
        if (!rootReady(moduleRoot) || !rootReady(dataRoot) || !selection.valid) return false;
        const auto receipt = std::filesystem::path(L"OptiScaler") / L"h024-assets.json";
        if (!plainRelative(dataRoot, receipt)) return false;
        const auto manifest = Read(dataRoot / receipt);
        if (!manifest.at("schema").is_number_integer() || manifest.at("schema") != 1 || manifest.at("release") != "H024" ||
            manifest.value("product_version", std::string{}) != "1.1") return false;
        const auto runtimes = Pins(manifest.at("runtime_files"));
        const auto models = Pins(manifest.at("model_files"));
        const auto present = [&](const std::filesystem::path& root, const Pin& pin)
        {
            const auto relative = Relative(pin.path);
            if (!plainRelative(root, relative)) return false;
            const auto path = root / relative;
            return std::filesystem::is_regular_file(path) && std::filesystem::file_size(path) == pin.bytes;
        };
        const auto check = [&](const std::filesystem::path& root, const Pin& pin)
        { return present(root, pin) && verify(root / Relative(pin.path), pin.bytes, pin.sha256); };
        const auto runtime = runtimes.find(selection.native ? "dlssnr-amd/lemmylevni/mochizukinative.dll" : "mochizukinrruntime.dll");
        // The data receipt describes the package, but only the DLL at the owned
        // path below the module root is executable evidence for the loader.
        if (runtime == runtimes.end() || !check(moduleRoot, runtime->second)) return false;
        const auto model = [&](const std::string& path, const std::string& expected)
        {
            const auto entry = models.find(Lower(path));
            return entry != models.end() && entry->second.sha256 == expected && check(dataRoot, entry->second);
        };
        if (selection.weights.empty() && !selection.native) return false; // an explicitly disabled native chain can open its controls
        for (const auto& weight : selection.weights)
            if (!model(weight.path, weight.sha256)) return false;
        // Pin the exact 0.1.0 shader/data family consumed by this route and every enabled layer.
        // A stale H024 size list or a present but corrupted shader must never claim readiness.
        for (const auto& shader : RequiredShaders)
        {
            if (!(shader.mask & selection.shaderMask)) continue;
            const auto entry = runtimes.find(Lower(shader.path));
            if (entry == runtimes.end() || entry->second.bytes != shader.bytes || entry->second.sha256 != shader.sha256 ||
                !check(dataRoot, entry->second)) return false;
        }
        return true;
    }
    catch (const std::exception&) { return false; }
}

template<class Verify>
bool VerifyMochi(const std::filesystem::path& root, const ModelSelection& selection, Verify verify)
{
    return VerifyMochi(root, root, selection, verify);
}

template<class Verify>
bool VerifyMochi(const std::filesystem::path& root, bool original, bool int4, Verify verify)
{
    return VerifyMochi(root, root, ResolveModelSelection(root, original, int4), verify);
}
}
