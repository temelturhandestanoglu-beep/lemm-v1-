#pragma once
// Lemmylevni 1.1.6 G2: bounded, reasoned log line for final-image guide rejections.
// The first rejection on a route is reported at once; after that at most one summary
// line per route every 10 s, carrying how many rejections it covers. Pure formatting and
// rate limiting: callers keep their Deactivate / RecoverableAdmission logic unchanged.
#include "XeFGFinalImageRetire.h"
#include "XeFGTagReject.h"
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <format>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>

namespace Lemmylevni::FgTagReject
{
enum class Route : std::uint8_t
{
    Dx11,
    Dx12,
    Dx9,
    Count
};

constexpr std::string_view RouteName(Route route)
{
    switch (route)
    {
    case Route::Dx11: return "dx11";
    case Route::Dx12: return "dx12";
    case Route::Dx9: return "dx9";
    case Route::Count: break;
    }
    return "unknown";
}

struct Sample
{
    std::string_view provider;
    bool motion = false, depth = false;
    // Only XeFG records reasons; other providers report "n/a".
    std::optional<xefg::TagReject> reason;
    bool active = false, paused = false, suppressed = false;
    std::uint64_t frame = 0, lastDispatched = 0;
};

class Limiter
{
  public:
    static constexpr std::uint64_t IntervalMs = 10000;

    // Counts one rejection. Returns the number of rejections the line covers when a line
    // is due now, otherwise nothing.
    std::optional<std::uint64_t> Note(std::uint64_t nowMs)
    {
        ++_pending;
        if (_started && nowMs - _lastLineMs < IntervalMs)
            return std::nullopt;
        _started = true;
        _lastLineMs = nowMs;
        const auto count = _pending;
        _pending = 0;
        return count;
    }

  private:
    bool _started = false;
    std::uint64_t _lastLineMs = 0, _pending = 0;
};

inline std::string Format(Route route, const Sample& sample, std::uint64_t count)
{
    const std::string_view reason = sample.reason ? xefg::TagRejectName(*sample.reason) : std::string_view("n/a");
    return std::format("FG-TAG-REJECT route={} provider={} motion={} depth={} reason={} count={} active={} paused={} "
                       "suppressed={} frame={} lastDispatched={}",
                       RouteName(route), sample.provider.empty() ? std::string_view("unknown") : sample.provider,
                       sample.motion ? 1 : 0, sample.depth ? 1 : 0, reason, count, sample.active ? 1 : 0,
                       sample.paused ? 1 : 0, sample.suppressed ? 1 : 0, sample.frame, sample.lastDispatched);
}

// One limiter per route, shared by every caller of that route.
inline std::optional<std::string> Note(Route route, const Sample& sample, std::uint64_t nowMs)
{
    static std::mutex mutex;
    static std::array<Limiter, static_cast<std::size_t>(Route::Count)> limiters {};
    const auto index = static_cast<std::size_t>(route);
    if (index >= limiters.size())
        return std::nullopt;
    std::optional<std::uint64_t> count;
    {
        std::lock_guard lock(mutex);
        count = limiters[index].Note(nowMs);
    }
    if (!count)
        return std::nullopt;
    return Format(route, sample, *count);
}

inline std::uint64_t NowMs()
{
    return static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
}

// Reads only side-effect-free getters; members a CPU fixture's fake does not have are skipped.
template <class Feature, class XeFG>
Sample MakeSample(Feature* fg, XeFG* xefgProvider, std::string_view provider, bool motion, bool depth)
{
    Sample sample;
    sample.provider = provider;
    sample.motion = motion;
    sample.depth = depth;
    if (xefgProvider)
    {
        if constexpr (requires { xefgProvider->LastTagReject(); })
            sample.reason = xefgProvider->LastTagReject();
        if constexpr (requires { xefgProvider->AdmissionSuppressed(); })
            sample.suppressed = xefgProvider->AdmissionSuppressed();
    }
    if (fg)
    {
        if constexpr (requires { fg->IsActive(); })
            sample.active = fg->IsActive();
        if constexpr (requires { fg->IsPaused(); })
            sample.paused = fg->IsPaused();
        if constexpr (requires { fg->FrameCount(); })
            sample.frame = fg->FrameCount();
        if constexpr (requires { fg->LastDispatchedFrame(); })
            sample.lastDispatched = fg->LastDispatchedFrame();
    }
    return sample;
}

template <class Feature, class XeFG>
std::optional<std::string> Describe(Route route, Feature* fg, XeFG* xefgProvider, std::string_view provider, bool motion,
                                    bool depth)
{
    return Note(route, MakeSample(fg, xefgProvider, provider, motion, depth), NowMs());
}
} // namespace Lemmylevni::FgTagReject
