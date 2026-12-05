#pragma once
// Lemmylevni 2.0 (GPL-3.0): the public start contract of danielblnc's NeuralHub host, version v0.10.0-pre.1.
//
// Taken from Lemmylevni 1.1.x (framegen/nvngx/DanielHostContract.h), NR only. The host is the user's own copy of
// NeuralHub (Patreon pre-release); nothing of it is shipped. It is loaded only when its size and SHA-256 are exactly
// the inspected v0.10.0-pre.1 build, and only through its three exports NeuralHub_HostAbi, NeuralHub_HostVersion and
// NeuralHub_HostStart with HostArgs ABI 1. No vendor code is patched.
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace Daniel010::Contract
{
inline constexpr std::size_t kHostSize = 15724544;
inline constexpr std::string_view kHostSha256 = "2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89";
inline constexpr std::string_view kVersion = "v0.10.0-pre.1";

inline bool AcceptIdentity(std::uintmax_t bytes, std::string_view sha256)
{
    return bytes == kHostSize && sha256 == kHostSha256;
}

// Retained UTF-16 paths and identifiers, verified against the exact host and its matching official stub.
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
    const char* loaderVersion = "v0.10.0-pre.1";
};
static_assert(sizeof(void*) != 8 || sizeof(HostArgs) == 80);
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
using VersionFn = const char* (*) ();
using StartFn = int (*)(const HostArgs*);
struct Exports
{
    AbiFn abi = nullptr;
    VersionFn version = nullptr;
    StartFn start = nullptr;
};
enum class StartResult
{
    MissingExports,
    AbiMismatch,
    VersionMismatch,
    InvalidPaths,
    Refused,
    Started
};
inline StartResult Bootstrap(const Exports& api, const HostArgs& args)
{
    if (!api.abi || !api.version || !api.start)
        return StartResult::MissingExports;
    if (api.abi() != 1)
        return StartResult::AbiMismatch;
    const char* version = api.version();
    if (!version || std::string_view(version) != kVersion)
        return StartResult::VersionMismatch;
    if (args.size != 80 || args.abi != 1 || !args.storeDirectory || !*args.storeDirectory || !args.runtimeDirectory ||
        !*args.runtimeDirectory || !args.dataDirectory || !*args.dataDirectory || !args.iniPath || !*args.iniPath ||
        !args.logPath || !*args.logPath || !args.gameDirectory || !*args.gameDirectory || !args.gameId ||
        !*args.gameId || !args.loaderName || std::string_view(args.loaderName) != "version" || !args.loaderVersion ||
        std::string_view(args.loaderVersion) != kVersion)
        return StartResult::InvalidPaths;
    // A nonzero return establishes bootstrap only, never GPU readiness.
    return api.start(&args) != 0 ? StartResult::Started : StartResult::Refused;
}

// One load per process: there is no safe unload or restart contract for the host.
class StartupGate
{
    enum class Phase
    {
        Idle,
        Preparing,
        Committed
    };
    std::atomic<Phase> phase { Phase::Idle };

  public:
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
    bool HostLoadCommitted() const { return phase.load(std::memory_order_acquire) == Phase::Committed; }
};

// The host's overlay toggle key is moved to 255, a key no keyboard sends.
inline constexpr std::string_view kGlobalSettings = "[Overlay]\r\nToggleKey=255\r\n";

// Same UTF-16 FNV-1a identifier convention as the matching original stub.
inline std::string GameId(std::u16string_view executable)
{
    std::uint32_t hash = 0x811c9dc5;
    for (char16_t character : executable)
    {
        if (character >= u'A' && character <= u'Z')
            character += u'a' - u'A';
        if (character == u'/')
            character = u'\\';
        hash = (hash ^ static_cast<unsigned char>(character)) * 0x01000193;
        hash = (hash ^ static_cast<unsigned char>(character >> 8)) * 0x01000193;
    }
    const auto slash = executable.find_last_of(u"/\\");
    auto stem = executable.substr(slash == executable.npos ? 0 : slash + 1);
    const auto dot = stem.find_last_of(u'.');
    if (dot != stem.npos)
        stem = stem.substr(0, dot);
    std::string name;
    for (char16_t character : stem.substr(0, 32))
    {
        if (character >= u'A' && character <= u'Z')
            character += u'a' - u'A';
        name += (character >= u'a' && character <= u'z') || (character >= u'0' && character <= u'9')
                    ? static_cast<char>(character)
                    : '_';
    }
    if (name.empty())
        name = "game";
    name += '-';
    static constexpr char digits[] = "0123456789abcdef";
    for (int shift = 28; shift >= 0; shift -= 4)
        name += digits[(hash >> shift) & 15];
    return name;
}
} // namespace Daniel010::Contract
