#pragma once
// Lemmylevni 2.0 (GPL-3.0): where the user's NeuralHub v0.10.0-pre.1 and its imported NR model are.
// Taken from Lemmylevni 1.1.x (framegen/nvngx/DanielRuntimePaths.h), NR slot only. Read-only discovery: finding the
// files proves nothing about their identity; Runtime.cpp checks sizes and SHA-256 before anything is loaded.
//
// Order:
//   runtime: [DanielMFG] RuntimePath, else <OptiScaler.dll folder>\DanielMFG\runtime, else the NeuralHub installer's
//            HKCU\Software\Danielblnc\NeuralHub RuntimePath.
//   data:    [DanielMFG] DataPath, else <OptiScaler.dll folder>\DanielMFG\data, else <StorePath>\data from the same
//   key.
//            A data folder counts only when its index.ini names a valid [nr] model inside it.
// An explicit path is authoritative: a bad one never falls through to another installation.
#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>

namespace Daniel010::Paths
{
struct Sources
{
    std::filesystem::path modDirectory;
    std::optional<std::filesystem::path> explicitRuntime, explicitData;
    std::filesystem::path registryRuntime, registryStore;
};
struct ModelRecord
{
    std::filesystem::path file;
    std::string sha256;
};
struct Binding
{
    std::filesystem::path runtimeDirectory, dataDirectory, storeDirectory, gameIni;
    ModelRecord nr;
    std::filesystem::path LogPath() const { return gameIni.parent_path() / L"daniel010.log"; }
};

inline bool HasFile(const std::filesystem::path& file)
{
    std::error_code ec;
    return std::filesystem::is_regular_file(file, ec) && std::filesystem::file_size(file, ec) > 0 && !ec;
}

// The record must name a file inside `data` (no root, no "..", no drive or UNC, no link out of it) with a 64-digit
// SHA-256. The digest is returned in lower case.
inline std::optional<ModelRecord> ValidateModel(const std::filesystem::path& data, std::optional<ModelRecord> record)
{
    if (!record || record->file.empty() || record->file.has_root_path() || record->sha256.size() != 64)
        return std::nullopt;
    const auto relative = record->file.generic_wstring();
    if (relative.front() == L'/' || relative.front() == L'\\' || relative.find(L':') != relative.npos)
        return std::nullopt;
    std::wstring segment;
    for (wchar_t ch : relative + L'/')
    {
        if (ch == L'/' || ch == L'\\')
        {
            if (segment == L"..")
                return std::nullopt;
            segment.clear();
        }
        else
            segment += ch;
    }
    for (char& ch : record->sha256)
    {
        if (ch >= 'A' && ch <= 'F')
            ch += 'a' - 'A';
        if (!(ch >= '0' && ch <= '9') && !(ch >= 'a' && ch <= 'f'))
            return std::nullopt;
    }
    const auto full = data / record->file;
    if (!HasFile(full))
        return std::nullopt;
    std::error_code ec;
    const auto canonicalData = std::filesystem::canonical(data, ec);
    if (ec)
        return std::nullopt;
    const auto canonicalFile = std::filesystem::canonical(full, ec);
    if (ec)
        return std::nullopt;
    const auto inside = canonicalFile.lexically_relative(canonicalData);
    if (inside.empty() || inside.has_root_path() || *inside.begin() == L"..")
        return std::nullopt;
    return record;
}

// readIndex(data) returns the [nr] File and Sha256 of data\index.ini, or nothing.
template <class ReadIndex> inline std::optional<Binding> Discover(const Sources& s, ReadIndex readIndex)
{
    if (s.modDirectory.empty() || !s.modDirectory.is_absolute())
        return std::nullopt;
    const auto local = s.modDirectory / L"DanielMFG";
    auto runtime = s.explicitRuntime.value_or(local / L"runtime");
    if (!s.explicitRuntime && !HasFile(runtime / L"neuralhub_host.dll"))
        runtime = s.registryRuntime;
    auto data = s.explicitData.value_or(local / L"data");
    auto nr = data.empty() ? std::optional<ModelRecord> {} : ValidateModel(data, readIndex(data));
    if (!s.explicitData && !nr && !s.registryStore.empty())
    {
        data = s.registryStore / L"data";
        nr = ValidateModel(data, readIndex(data));
    }
    if (runtime.empty() || data.empty() || !runtime.is_absolute() || !data.is_absolute() ||
        !HasFile(runtime / L"neuralhub_host.dll") || !nr)
        return std::nullopt;
    return Binding { runtime, data, local / L"store", local / L"neuralhub.ini", std::move(*nr) };
}

// This process's own settings session, so two games never share the host's INI or store.
inline std::optional<Binding> ForProcessSession(const Binding& discovered, std::uint32_t pid, std::uint64_t birth)
{
    if (!pid || !birth)
        return std::nullopt;
    const auto session =
        discovered.gameIni.parent_path() / L"sessions" / (std::to_wstring(pid) + L"-" + std::to_wstring(birth));
    auto result = discovered;
    result.storeDirectory = session / L"store";
    result.gameIni = session / L"neuralhub.ini";
    return result;
}
} // namespace Daniel010::Paths
