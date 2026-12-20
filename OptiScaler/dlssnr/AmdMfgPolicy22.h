#pragma once
#include <cstdint>

// The pinned signed SDK was audited for this provider. Never treat a position
// in ffxQuery's result list, or a marketing version string, as an ABI.
namespace LemmyAmd22
{
inline constexpr uint64_t Native402 = 0xf600000001000002ULL;
// The DX11 bridge publishes swapchainInteropApi only after the FG swapchain
// succeeds. Tag the synchronous creation on this thread, including nested calls.
inline thread_local bool creatingDx11Bridge = false;
class ScopedDx11Bridge
{
    const bool previous = creatingDx11Bridge;

  public:
    ScopedDx11Bridge() { creatingDx11Bridge = true; }
    ~ScopedDx11Bridge() { creatingDx11Bridge = previous; }
    ScopedDx11Bridge(const ScopedDx11Bridge&) = delete;
    ScopedDx11Bridge& operator=(const ScopedDx11Bridge&) = delete;
};
inline constexpr bool Windows11Version(bool known, unsigned major, unsigned minor, unsigned build)
{
    return known && major == 10 && minor == 0 && build >= 22000;
}
// A bridge needs an explicit final-image route. A missing or paused game upscaler
// cannot opt a modern profile into synthetic motion vectors.
inline bool Eligible(bool nativeWindows11, bool dx12Presenter, bool upscalerInput, unsigned vendor, unsigned device,
                     bool finalImage = false)
{
    return (!creatingDx11Bridge || finalImage) && nativeWindows11 && dx12Presenter && upscalerInput &&
           vendor == 0x1002 && device >= 0x7550 && device <= 0x759f;
}
enum class FgStatus
{
    Off,
    MissingInput,
    MissingSwapchain,
    Stock,
    Idle,
    Paused,
    Ready
};
// Report the session being used. A configuration edit alone cannot select a live provider.
inline constexpr FgStatus Explain(bool amd, bool enabled, bool waitingForUpscaler, bool hasSwapchain, bool bound,
                                  bool active, bool paused)
{
    if (!enabled)
        return FgStatus::Off;
    if (waitingForUpscaler)
        return FgStatus::MissingInput;
    if (!hasSwapchain)
        return FgStatus::MissingSwapchain;
    if (amd && !bound)
        return FgStatus::Stock;
    if (!active)
        return FgStatus::Idle;
    return paused ? FgStatus::Paused : FgStatus::Ready;
}
inline constexpr bool ValidCount(uint64_t count) { return count > 0 && count <= 256; }
inline int Select(const uint64_t* ids, const char* const* names, uint64_t count, bool amd, int configured)
{
    if (!ValidCount(count) || !ids || !names)
        return -1;
    if (amd)
    {
        for (uint64_t i = 0; i < count; ++i)
            if (ids[i] == Native402 && names[i] && *names[i])
                return static_cast<int>(i);
        return -1;
    }
    const int index = configured >= 0 && static_cast<uint64_t>(configured) < count ? configured : 0;
    return names[index] && *names[index] ? index : -1;
}
} // namespace LemmyAmd22
