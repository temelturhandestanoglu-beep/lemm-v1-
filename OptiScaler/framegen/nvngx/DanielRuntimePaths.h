#pragma once
#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>

namespace DanielRuntime::Paths
{
struct Sources
{
    std::filesystem::path modDirectory;
    std::optional<std::filesystem::path> explicitRuntime, explicitData;
    std::filesystem::path registryRuntime, registryStore;
    std::filesystem::path legacyLibraryDirectory;
    std::filesystem::path managedRuntime {};
};
struct ModelRecord { std::filesystem::path file; std::string sha256; };
struct Binding
{
    std::filesystem::path runtimeDirectory, dataDirectory, storeDirectory, gameIni, modelFile;
    std::string modelSha256;
};
enum class Slot { Nr, Fg };
struct SharedBinding
{
    std::filesystem::path runtimeDirectory, dataDirectory, storeDirectory, gameIni;
    std::optional<ModelRecord> nr, fg;
    std::filesystem::path LogPath() const { return gameIni.parent_path() / L"daniel-mfg.log"; }
};
// Project read-only discovery to one process lifetime. Vendor ABI basenames are fixed.
inline std::optional<SharedBinding> ForProcessSession(const SharedBinding& discovered,
                                                      std::uint32_t pid, std::uint64_t birth)
{
    if (!pid || !birth) return std::nullopt;
    const auto session = discovered.gameIni.parent_path() / L"sessions" /
                         (std::to_wstring(pid) + L"-" + std::to_wstring(birth));
    auto result = discovered;
    result.storeDirectory = session / L"store";
    result.gameIni = session / L"neuralhub.ini";
    return result;
}
inline bool HasFile(const std::filesystem::path& file)
{
    std::error_code ec;
    return std::filesystem::is_regular_file(file, ec) && std::filesystem::file_size(file, ec) > 0 && !ec;
}
inline std::optional<ModelRecord> ValidateModel(const std::filesystem::path& data,
                                                std::optional<ModelRecord> record)
{
    if (!record || record->file.empty() || record->file.has_root_path() || record->sha256.size() != 64)
        return std::nullopt;
    // Test both separators on every platform; Windows also rejects drive/UNC paths.
    const auto relative = record->file.generic_wstring();
    if (relative.front() == L'/' || relative.front() == L'\\' || relative.find(L':') != relative.npos)
        return std::nullopt;
    std::wstring segment;
    for (wchar_t ch : relative + L'/')
    {
        if (ch == L'/' || ch == L'\\')
        {
            if (segment == L"..") return std::nullopt;
            segment.clear();
        }
        else segment += ch;
    }
    for (char& ch : record->sha256)
    {
        if (ch >= 'A' && ch <= 'F') ch += 'a' - 'A';
        if (!(ch >= '0' && ch <= '9') && !(ch >= 'a' && ch <= 'f')) return std::nullopt;
    }
    const auto full = data / record->file;
    if (!HasFile(full)) return std::nullopt;
    // Symlinks/junctions must not move the imported model outside DataDirectory.
    std::error_code ec;
    const auto canonicalData = std::filesystem::canonical(data, ec);
    if (ec) return std::nullopt;
    const auto canonicalFile = std::filesystem::canonical(full, ec);
    if (ec) return std::nullopt;
    const auto inside = canonicalFile.lexically_relative(canonicalData);
    if (inside.empty() || inside.has_root_path() || *inside.begin() == L"..") return std::nullopt;
    return record;
}
// Read-only discovery, with the platform INI reader injected. Explicit invalid
// paths never select a different installation. Presence is not identity/GPU proof.
template <class ReadIndex> inline std::optional<Binding> Discover(const Sources& s, ReadIndex readIndex)
{
    if (s.modDirectory.empty() || !s.modDirectory.is_absolute()) return std::nullopt;
    const auto local = s.modDirectory / L"DanielMFG";
    auto runtime = s.explicitRuntime.value_or(local / L"runtime");
    if (!s.explicitRuntime && !HasFile(runtime / L"neuralhub_host.dll")) runtime = s.registryRuntime;
    auto data = s.explicitData.value_or(local / L"data");
    auto record = data.empty() ? std::nullopt : ValidateModel(data, readIndex(data));
    if (!s.explicitData && !record)
    {
        data = s.registryStore.empty() ? std::filesystem::path{} : s.registryStore / L"data";
        if (!data.empty()) record = ValidateModel(data, readIndex(data));
    }
    if (runtime.empty() || data.empty() || !runtime.is_absolute() || !data.is_absolute() ||
        !HasFile(runtime / L"neuralhub_host.dll") || !record) return std::nullopt;
    return Binding { runtime, data, local / L"store", local / L"neuralhub.ini",
                     data / record->file, record->sha256 };
}

// A shared host has exactly one DataDirectory. Choose a root once, then keep
// NR and FG records independent inside it; never mix records from two stores.
// An explicit data root stays authoritative even when one/both records are bad.
template <class ReadIndex> inline std::optional<SharedBinding> DiscoverShared(
    const Sources& s, ReadIndex readIndex, bool wantNr, bool wantFg)
{
    if (s.modDirectory.empty() || !s.modDirectory.is_absolute()) return std::nullopt;
    const auto local = s.modDirectory / L"DanielMFG";
    const auto legacy = s.legacyLibraryDirectory / L"DanielMFG";
    const bool haveLegacy = s.legacyLibraryDirectory.is_absolute() && legacy != local;
    const bool haveManagedRuntime = s.managedRuntime.is_absolute() &&
                                    HasFile(s.managedRuntime / L"neuralhub_host.dll");
    auto runtime = s.explicitRuntime.value_or(haveManagedRuntime ? s.managedRuntime : local / L"runtime");
    if (!s.explicitRuntime && !HasFile(runtime / L"neuralhub_host.dll"))
    {
        runtime = haveLegacy && HasFile(legacy / L"runtime" / L"neuralhub_host.dll")
                      ? legacy / L"runtime" : s.registryRuntime;
    }
    auto data = s.explicitData.value_or(local / L"data");
    auto read = [&](Slot slot) { return data.empty() ? std::optional<ModelRecord>{}
                                                   : ValidateModel(data, readIndex(data, slot)); };
    auto nr = read(Slot::Nr), fg = read(Slot::Fg);
    const auto hasWanted = [&] { return (wantNr && nr) || (wantFg && fg) || (!wantNr && !wantFg && (nr || fg)); };
    if (!s.explicitData && !hasWanted() && haveLegacy)
    {
        data = legacy / L"data"; nr = read(Slot::Nr); fg = read(Slot::Fg);
    }
    if (!s.explicitData && !hasWanted() && !s.registryStore.empty())
    {
        data = s.registryStore / L"data"; nr = read(Slot::Nr); fg = read(Slot::Fg);
    }
    // KUR stages one complete private store. It may fill a missing requested
    // slot, but never replace an already selected user model with stale bytes.
    // Explicit data roots remain authoritative, including incomplete roots.
    if (!s.explicitData && (wantNr || wantFg) && ((wantNr && !nr) || (wantFg && !fg)))
    {
        const auto managed = s.modDirectory / L"OptiScaler" / L"DanielMFG" / L"lemmylevni-data";
        auto managedNr = ValidateModel(managed, readIndex(managed, Slot::Nr));
        auto managedFg = ValidateModel(managed, readIndex(managed, Slot::Fg));
        const bool complete = (!wantNr || managedNr) && (!wantFg || managedFg);
        const bool preservesNr = !wantNr || !nr || (managedNr && nr->sha256 == managedNr->sha256);
        const bool preservesFg = !wantFg || !fg || (managedFg && fg->sha256 == managedFg->sha256);
        if (complete && preservesNr && preservesFg)
        {
            data = managed; nr = std::move(managedNr); fg = std::move(managedFg);
        }
    }
    if (runtime.empty() || data.empty() || !runtime.is_absolute() || !data.is_absolute() ||
        !HasFile(runtime / L"neuralhub_host.dll")) return std::nullopt;
    return SharedBinding{ runtime, data, local / L"store", local / L"neuralhub.ini", std::move(nr), std::move(fg) };
}
} // namespace DanielRuntime::Paths
