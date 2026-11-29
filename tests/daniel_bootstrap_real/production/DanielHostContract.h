#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace DanielRuntime::Contract
{
inline constexpr std::size_t kHostSize = 12127744;
inline constexpr std::string_view kHostSha256 =
    "5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b";
inline constexpr std::string_view kVersion = "v0.9.0-pre3";
inline constexpr int kOverlayToggleKey = 255;

struct HostIdentity
{
    std::size_t bytes;
    std::string_view sha256, version;
};
// Only these exact inspected binaries use the ABI below. File size selects a
// candidate, never grants trust: CheckedAsset still verifies its SHA-256 before
// any settings write or load, and the loaded export must match this version.
inline constexpr HostIdentity kKnownHosts[] = {
    { kHostSize, kHostSha256, kVersion },
    { 15724544, "2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89", "v0.10.0-pre.1" }
};
inline const HostIdentity* FindHostBySize(std::uintmax_t bytes)
{
    for (const auto& host : kKnownHosts)
        if (host.bytes == bytes) return &host;
    return nullptr;
}
inline const HostIdentity* FindHostByVersion(std::string_view version)
{
    for (const auto& host : kKnownHosts)
        if (host.version == version) return &host;
    return nullptr;
}

// ABI 1 verified against each exact known host and its matching official stub.
// These are retained UTF-16 paths/identifiers, not private callback slots.
struct HostArgs
{
    std::uint32_t size = 80, abi = 1;
    const wchar_t* storeDirectory = nullptr;
    const wchar_t* runtimeDirectory = nullptr;
    const wchar_t* dataDirectory = nullptr;
    const wchar_t* iniPath = nullptr;
    const wchar_t* logPath = nullptr;
    const wchar_t* gameDirectory = nullptr;
    const wchar_t* gameId = nullptr;
    const char* loaderName = "version";
    const char* loaderVersion = "v0.9.0-pre3";
};
static_assert(sizeof(void*) != 8 || sizeof(HostArgs) == 80);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, size) == 0);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, abi) == 4);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, storeDirectory) == 8);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, runtimeDirectory) == 16);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, dataDirectory) == 24);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, iniPath) == 32);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, logPath) == 40);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, gameDirectory) == 48);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, gameId) == 56);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, loaderName) == 64);
static_assert(sizeof(void*) != 8 || offsetof(HostArgs, loaderVersion) == 72);
using AbiFn = std::uint32_t (*)();
using VersionFn = const char* (*)();
using StartFn = int (*)(const HostArgs*);
struct Exports { AbiFn abi = nullptr; VersionFn version = nullptr; StartFn start = nullptr; };
enum class StartResult { MissingExports, AbiMismatch, VersionMismatch, InvalidPaths, Refused, Started };
inline bool AcceptIdentity(std::size_t bytes, std::string_view sha256)
{
    const auto* host = FindHostBySize(bytes);
    return host && host->sha256 == sha256;
}
inline StartResult Bootstrap(const Exports& api, const HostArgs& args)
{
    if (!api.abi || !api.version || !api.start) return StartResult::MissingExports;
    if (api.abi() != 1) return StartResult::AbiMismatch;
    const char* version = api.version();
    if (!version || !FindHostByVersion(version)) return StartResult::VersionMismatch;
    if (args.size != 80 || args.abi != 1 ||
        !args.storeDirectory || !*args.storeDirectory || !args.runtimeDirectory || !*args.runtimeDirectory ||
        !args.dataDirectory || !*args.dataDirectory || !args.iniPath || !*args.iniPath ||
        !args.logPath || !*args.logPath || !args.gameDirectory || !*args.gameDirectory ||
        !args.gameId || !*args.gameId || !args.loaderName || std::string_view(args.loaderName) != "version" ||
        !args.loaderVersion || !FindHostByVersion(args.loaderVersion))
        return StartResult::InvalidPaths;
    // loaderVersion is taken from the exact on-disk identity checked by the
    // caller. Two separately supported versions must never be mixed.
    if (std::string_view(version) != args.loaderVersion) return StartResult::VersionMismatch;
    // A nonzero return establishes bootstrap only, never FG/GPU readiness.
    return api.start(&args) != 0 ? StartResult::Started : StartResult::Refused;
}

// Preparation may retry explicitly. A load attempt consumes the only supported
// lifetime; there is no safe unload/restart contract, including on later failure.
class StartupGate
{
    enum class Phase { Idle, Preparing, Committed };
    std::atomic<Phase> phase { Phase::Idle };
public:
    bool CanRetry() const { return phase.load(std::memory_order_acquire) == Phase::Idle; }
    bool HostLoadCommitted() const { return phase.load(std::memory_order_acquire) == Phase::Committed; }
    bool TryBegin()
    {
        auto expected = Phase::Idle;
        return phase.compare_exchange_strong(expected, Phase::Preparing, std::memory_order_acq_rel);
    }
    void PreparationFailed()
    {
        auto expected = Phase::Preparing;
        phase.compare_exchange_strong(expected, Phase::Idle, std::memory_order_acq_rel);
    }
    bool CommitHostLoad()
    {
        auto expected = Phase::Preparing;
        return phase.compare_exchange_strong(expected, Phase::Committed, std::memory_order_acq_rel);
    }
};
inline bool SuppressOverlayKey(int vk, bool exactVerifiedHostCaller)
{
    return vk == kOverlayToggleKey && exactVerifiedHostCaller;
}
inline constexpr std::string_view kGlobalSettings = "[Overlay]\r\nToggleKey=255\r\n";
inline constexpr std::string_view kGameSettings =
    "[Enhancement]\r\nProvider=Off\r\n"
    "[Upscaling]\r\nProvider=Passthrough\r\n"
    "[RayReconstruction]\r\nProvider=Passthrough\r\n"
    "[FrameGeneration]\r\nProvider=DLSS-FG\r\nMultiplierMode=Game\r\n"
    "[Compatibility]\r\nGpuSpoof=Off\r\n";

// Same UTF-16 FNV-1a identifier convention as the matching original stub.
inline std::string GameId(std::u16string_view executable)
{
    std::uint32_t hash = 0x811c9dc5;
    for (char16_t character : executable)
    {
        if (character >= u'A' && character <= u'Z') character += u'a' - u'A';
        if (character == u'/') character = u'\\';
        hash = (hash ^ static_cast<unsigned char>(character)) * 0x01000193;
        hash = (hash ^ static_cast<unsigned char>(character >> 8)) * 0x01000193;
    }
    const auto slash = executable.find_last_of(u"/\\");
    auto stem = executable.substr(slash == executable.npos ? 0 : slash + 1);
    const auto dot = stem.find_last_of(u'.');
    if (dot != stem.npos) stem = stem.substr(0, dot);
    std::string name;
    for (char16_t character : stem.substr(0, 32))
    {
        if (character >= u'A' && character <= u'Z') character += u'a' - u'A';
        name += (character >= u'a' && character <= u'z') || (character >= u'0' && character <= u'9')
                    ? static_cast<char>(character) : '_';
    }
    if (name.empty()) name = "game";
    name += '-';
    static constexpr char digits[] = "0123456789abcdef";
    for (int shift = 28; shift >= 0; shift -= 4) name += digits[(hash >> shift) & 15];
    return name;
}
} // namespace DanielRuntime::Contract
