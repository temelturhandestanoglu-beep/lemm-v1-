#pragma once
// Lemmylevni 1.1.6 G3: retire final-image XeFG for the current swapchain after persistent guide rejection.
//
// Applies only to a route whose XeFG has never presented a dispatched frame in this tracker's lifetime (no
// interpolation was ever produced, so nothing visible is lost). After RejectLimit counted rejections in a row the
// route calls Deactivate() once and then skips StartNewFrame, tagging and EvaluateState (which would Activate again)
// for this swapchain. The game keeps presenting on the existing FG-off path. A swapchain or provider change, an FG
// output change or FGEnabled false -> true starts over.
//
// LastDispatchedFrame() is not used as the "never dispatched" signal: IFGFeature::StartNewFrame moves it forward on a
// frame-count jump without any dispatch. XeFG's matched present count (a present that carried a frame Dispatch()
// prepared) is used instead; once seen non-zero, the route never retires until it starts over.
#include "XeFGTagReject.h"
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <format>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>

namespace Lemmylevni::FinalImageRetire
{
constexpr std::uint32_t RejectLimit = 600;

enum class Route : std::uint8_t
{
    Dx11,
    Dx12,
    Count
};

constexpr std::string_view RouteName(Route route)
{
    switch (route)
    {
    case Route::Dx11: return "dx11";
    case Route::Dx12: return "dx12";
    case Route::Count: break;
    }
    return "unknown";
}

// No printf conversions: ImGuiToast takes its content as a format string.
inline constexpr char NotificationText[] = "Ara kare bu oyunda hazırlanamadı (hareket/derinlik kabul edilmedi).\n"
                                           "Oyun ara karesiz sürüyor. Ayrıntı: OptiScaler.log";

// Read by the menu: one deferred notification per retirement, and the status line while a retired route has FG on.
inline std::atomic<bool> notificationPending { false };
inline std::array<std::atomic<bool>, static_cast<std::size_t>(Route::Count)> shown {};

inline bool TakeNotification() { return notificationPending.exchange(false, std::memory_order_acq_rel); }

inline bool Active()
{
    for (const auto& route : shown)
        if (route.load(std::memory_order_acquire))
            return true;
    return false;
}

class Tracker
{
  public:
    // Once per present, before any FG work. `dispatched` is XeFG's matched present count, or nothing when the
    // provider cannot report it (then the route never retires). Returns true while retired with FG on.
    bool Begin(const void* swapchain, const void* provider, int output, bool fgEnabled,
               std::optional<std::uint64_t> dispatched)
    {
        if (!_known || swapchain != _swapchain || provider != _provider || output != _output ||
            (fgEnabled && !_lastEnabled))
            Reset(swapchain, provider, output);
        _lastEnabled = fgEnabled;
        Observe(dispatched);
        ++_presents;
        return _retired && fgEnabled;
    }

    // A usable frame whose motion and depth were offered to XeFG. Returns true exactly once, when the route retires.
    bool Offered(bool accepted, std::optional<std::uint64_t> dispatched)
    {
        Observe(dispatched);
        if (_retired || !_known)
            return false;
        if (accepted)
        {
            _rejects = 0;
            return false;
        }
        if (++_rejects < RejectLimit || _dispatched)
            return false;
        _retired = true;
        return true;
    }

    bool Retired() const { return _retired; }
    bool Shown() const { return _retired && _lastEnabled; }
    std::uint32_t Rejects() const { return _rejects; }
    std::uint64_t Presents() const { return _presents; }

  private:
    void Reset(const void* swapchain, const void* provider, int output)
    {
        _known = true;
        _swapchain = swapchain;
        _provider = provider;
        _output = output;
        _lastEnabled = _retired = _dispatched = false;
        _rejects = 0;
        _presents = 0;
    }

    void Observe(std::optional<std::uint64_t> dispatched)
    {
        if (!dispatched || *dispatched)
            _dispatched = true;
    }

    const void* _swapchain = nullptr;
    const void* _provider = nullptr;
    int _output = -1;
    bool _known = false, _lastEnabled = false, _retired = false, _dispatched = false;
    std::uint32_t _rejects = 0;
    std::uint64_t _presents = 0;
};

struct RouteState
{
    std::mutex mutex;
    Tracker tracker;
};

inline RouteState& For(Route route)
{
    static std::array<RouteState, static_cast<std::size_t>(Route::Count)> routes;
    return routes[static_cast<std::size_t>(route) < routes.size() ? static_cast<std::size_t>(route) : 0];
}

template <class XeFG> std::optional<std::uint64_t> Dispatched(XeFG* provider)
{
    if constexpr (requires { provider->SuccessfulPresents(); })
        return provider ? std::optional<std::uint64_t>(provider->SuccessfulPresents()) : std::nullopt;
    else
        return std::nullopt;
}

template <class XeFG> std::string Line(Route route, XeFG* provider, std::uint64_t presents)
{
    std::string reason = "n/a", counts;
    if constexpr (requires { provider->LastTagReject(); provider->TagRejectCount(xefg::TagReject::None); })
    {
        if (provider)
        {
            reason = std::string(xefg::TagRejectName(provider->LastTagReject()));
            for (std::size_t i = 1; i < static_cast<std::size_t>(xefg::TagReject::Count); ++i)
            {
                const auto value = static_cast<xefg::TagReject>(i);
                if (const auto count = provider->TagRejectCount(value))
                    counts += std::format("{}{}:{}", counts.empty() ? "" : ",", xefg::TagRejectName(value), count);
            }
        }
    }
    return std::format("FG-FINAL-IMAGE-RETIRED route={} reason={} presents={} counts={}", RouteName(route), reason,
                       presents, counts.empty() ? std::string("none") : counts);
}

// Once per present, before StartNewFrame / EvaluateState. True: skip all FG work for this present. Never during
// shutdown, so the normal teardown still runs.
template <class XeFG>
bool Skip(Route route, const void* swapchain, XeFG* provider, int output, bool fgEnabled, bool shuttingDown)
{
    auto& state = For(route);
    std::lock_guard lock(state.mutex);
    const bool retired = state.tracker.Begin(swapchain, provider, output, fgEnabled, Dispatched(provider));
    shown[static_cast<std::size_t>(route)].store(state.tracker.Shown(), std::memory_order_release);
    return retired && !shuttingDown;
}

// After a usable frame's motion and depth were offered. When the route retires now it deactivates `fg` once,
// queues one notification and returns the log line; the caller then skips its own Deactivate for this frame.
template <class Feature, class XeFG>
std::optional<std::string> Offer(Route route, Feature* fg, XeFG* provider, bool accepted)
{
    if (!fg || !provider)
        return std::nullopt;
    std::uint64_t presents = 0;
    {
        auto& state = For(route);
        std::lock_guard lock(state.mutex);
        if (!state.tracker.Offered(accepted, Dispatched(provider)))
            return std::nullopt;
        presents = state.tracker.Presents();
        shown[static_cast<std::size_t>(route)].store(state.tracker.Shown(), std::memory_order_release);
    }
    fg->Deactivate();
    notificationPending.store(true, std::memory_order_release);
    return Line(route, provider, presents);
}
} // namespace Lemmylevni::FinalImageRetire
