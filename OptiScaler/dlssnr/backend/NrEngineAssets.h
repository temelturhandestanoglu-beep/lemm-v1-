#pragma once
#include <json.hpp>
#include "NrMochiShaderFiles.h"
#include "NrAssetModelSelection.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <filesystem>
#include <string_view>
#include <fstream>
#include <map>
#include <string>
#include <stdexcept>
#include <vector>
#include <cstdint>
#ifdef _WIN32
#include <windows.h>
#else
#include <sys/stat.h>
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
// "1.1" (H024 schema owner) or a 1.1.x / 1.1.x.y product release written by the
// installer (1.1.7.1 added the fourth part). Each number has 1-4 digits.
inline bool ProductVersionAccepted(const std::string& v)
{
    if (v == "1.1") return true;
    if (v.size() < 5 || v.compare(0, 4, "1.1.") != 0) return false;
    const auto number = [](std::string_view part) {
        return !part.empty() && part.size() <= 4 &&
               std::all_of(part.begin(), part.end(), [](unsigned char c) { return c >= '0' && c <= '9'; });
    };
    const std::string_view rest = std::string_view(v).substr(4);
    const auto dot = rest.find('.');
    return dot == std::string_view::npos ? number(rest) : number(rest.substr(0, dot)) && number(rest.substr(dot + 1));
}
// Inline storage is shared by all callers/TUs, including different verifier template types.
enum class MochiReject { Schema, Release, ProductVersion, Roots, Manifest, Selection, Runtime, Model, Shader, Count };
inline std::array<std::atomic_bool, static_cast<std::size_t>(MochiReject::Count)> MochiWarnings {};
inline bool RejectMochiOnce(MochiReject reason, const char* name, std::string_view found) noexcept
{
    if (!MochiWarnings[static_cast<std::size_t>(reason)].exchange(true, std::memory_order_relaxed))
    {
        // Diagnostics must not turn an ordinary asset rejection into an exception.
        try { LOG_WARN("Mochizuki bildirimi reddedildi: {} (bulunan: {})", name, found); }
        catch (...) {}
    }
    return false;
}
inline bool PlainAssetEntry(const std::filesystem::path& path)
{
#ifdef _WIN32
    const auto attributes = GetFileAttributesW(path.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_REPARSE_POINT);
#else
    const auto status = std::filesystem::symlink_status(path);
    return std::filesystem::exists(status) && !std::filesystem::is_symlink(status);
#endif
}
inline bool PlainRelative(const std::filesystem::path& root, const std::filesystem::path& relative)
{
    auto path = root;
    for (const auto& part : relative)
    {
        path /= part;
        if (!PlainAssetEntry(path)) return false;
    }
    return true;
}

inline const std::filesystem::path ManifestPath = std::filesystem::path("OptiScaler") / "h024-assets.json";
enum class AssetGroup { Runtime, Model, Shader };
template<class Visit>
bool ForEachPayload(const ModelSelection& selection,Visit visit)
{
    if(!visit(AssetGroup::Runtime,selection.native ? "dlssnr-amd/lemmylevni/MochizukiNative.dll" :
              "MochizukiNrRuntime.dll",0,std::string_view{}))return false;
    for(const auto& weight:selection.weights)
        if(!visit(AssetGroup::Model,weight.path,0,weight.sha256))return false;
    for(const auto& shader:RequiredShaders)
        if((shader.mask & selection.shaderMask) && !visit(AssetGroup::Shader,shader.path,shader.bytes,shader.sha256))
            return false;
    return true;
}

struct FileIdentity {
    std::filesystem::path path;
    std::filesystem::file_type type{};
    bool plain=false;
    std::uintmax_t size{};
    std::filesystem::file_time_type stamp{};
    std::uint64_t volume{},file{};
    bool operator==(const FileIdentity&) const=default;
};
struct PayloadIdentity {
    std::vector<FileIdentity> files;
    bool complete=true;
    bool operator==(const PayloadIdentity&) const=default;
};

inline PayloadIdentity ObservePayloads(const std::filesystem::path& module,const std::filesystem::path& data,
                                       const ModelSelection& selection)
{
    PayloadIdentity result;
    const auto observe=[&](const std::filesystem::path& root,const std::filesystem::path& relative){
        auto& file=result.files.emplace_back();
        file.path=root/relative;
        std::error_code ec;
        file.type=std::filesystem::symlink_status(file.path,ec).type();
        if(ec==std::errc::no_such_file_or_directory)return;
        if(ec){result.complete=false;return;}
        file.plain=PlainRelative(root,relative);
        if(!file.plain || file.type!=std::filesystem::file_type::regular)return;
        file.size=std::filesystem::file_size(file.path,ec);
        if(ec){result.complete=false;return;}
        file.stamp=std::filesystem::last_write_time(file.path,ec);
        if(ec){result.complete=false;return;}
#ifdef _WIN32
        const auto handle=CreateFileW(file.path.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                                      nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
        if(handle==INVALID_HANDLE_VALUE){result.complete=false;return;}
        BY_HANDLE_FILE_INFORMATION info{};
        if(GetFileInformationByHandle(handle,&info)){
            file.volume=info.dwVolumeSerialNumber;
            file.file=(std::uint64_t(info.nFileIndexHigh)<<32)|info.nFileIndexLow;
            file.plain=!(info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT);
        }else result.complete=false;
        CloseHandle(handle);
#else
        struct stat metadata{};
        if(::lstat(file.path.c_str(),&metadata)==0){file.volume=metadata.st_dev;file.file=metadata.st_ino;}
        else result.complete=false;
#endif
    };
    observe(data,ManifestPath);
    ForEachPayload(selection,[&](AssetGroup group,const std::string& path,std::uint64_t,std::string_view){
        observe(group==AssetGroup::Runtime?module:data,Relative(path));return true;
    });
    return result;
}
// The picker hashes payloads on explicit validation. Receipt availability flags are ignored.
template<class Verify>
bool VerifyMochi(const std::filesystem::path& moduleRoot, const std::filesystem::path& dataRoot,
                 const ModelSelection& selection, Verify verify)
{
    try
    {
        const auto rootReady = [](const std::filesystem::path& root)
        {
            // Approved installation roots can be reached through library junctions.
            // Reparse rejection applies to the owned relative payload paths below.
            return !root.empty() && root.is_absolute() && std::filesystem::is_directory(root);
        };
        if (!rootReady(moduleRoot) || !rootReady(dataRoot))
            return RejectMochiOnce(MochiReject::Roots, "roots", moduleRoot.generic_string() + " | " + dataRoot.generic_string());
        if (!selection.valid) return RejectMochiOnce(MochiReject::Selection, "selection", selection.reason);
        if (!PlainRelative(dataRoot, ManifestPath))
            return RejectMochiOnce(MochiReject::Manifest, "manifest", (dataRoot / ManifestPath).generic_string());
        const auto manifest = Read(dataRoot / ManifestPath);
        if (!manifest.contains("schema") || !manifest.at("schema").is_number_integer() || manifest.at("schema") != 1)
            return RejectMochiOnce(MochiReject::Schema, "schema", manifest.contains("schema") ? manifest.at("schema").dump() : "missing");
        if (!manifest.contains("release") || manifest.at("release") != "H024")
            return RejectMochiOnce(MochiReject::Release, "release", manifest.contains("release") ? manifest.at("release").dump() : "missing");
        if (manifest.contains("product_version") && !manifest.at("product_version").is_string())
            return RejectMochiOnce(MochiReject::ProductVersion, "product_version", manifest.at("product_version").dump());
        if (!ProductVersionAccepted(manifest.value("product_version", std::string{})))
            return RejectMochiOnce(MochiReject::ProductVersion, "product_version", manifest.value("product_version", std::string{}));
        const auto runtimes = Pins(manifest.at("runtime_files"));
        const auto models = Pins(manifest.at("model_files"));
        if(selection.weights.empty() && !selection.native)
            return RejectMochiOnce(MochiReject::Model, "model_digest", "empty selected weights");
        return ForEachPayload(selection,[&](AssetGroup group,const std::string& path,std::uint64_t bytes,std::string_view sha){
            const auto& entries=group==AssetGroup::Model?models:runtimes;
            const auto item=entries.find(Lower(path));
            const auto reason = group==AssetGroup::Runtime ? MochiReject::Runtime :
                                group==AssetGroup::Model ? MochiReject::Model : MochiReject::Shader;
            const char* name = group==AssetGroup::Runtime ? "runtime_dll" :
                               group==AssetGroup::Model ? "model_digest" : "shader_mask";
            if(item==entries.end() || (bytes && bytes!=item->second.bytes) ||
               (group!=AssetGroup::Runtime && sha!=item->second.sha256))
                return RejectMochiOnce(reason, name, path + ": manifest pin mismatch");
            const auto& root=group==AssetGroup::Runtime?moduleRoot:dataRoot;
            const auto relative=Relative(path);
            const auto file=root/relative;
            if (!(PlainRelative(root,relative) && std::filesystem::is_regular_file(file) &&
                  std::filesystem::file_size(file)==item->second.bytes && verify(file,item->second.bytes,item->second.sha256)))
                return RejectMochiOnce(reason, name, path + ": payload validation failed");
            return true;
        });
    }
    catch (const std::exception& error) { return RejectMochiOnce(MochiReject::Manifest, "manifest", error.what()); }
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
