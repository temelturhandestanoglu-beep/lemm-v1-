#pragma once
#include "XeFG_DynamicTiming.h"
#include <cstdint>
#include <mutex>
#include <optional>
#include <utility>

namespace xefg
{
// A ticket identifies the existing SDK present query, not a display scanout or
// an exact generated-frame group. Capture it before Present; completing it
// after a context/count/geometry epoch has changed is rejected.
struct PresentTicket
{
    std::uint64_t epoch = 0, serial = 0;
    std::uintptr_t context = 0;
    int acceptedInterpolations = 0;
    bool generationEnabled = false;
};

struct DynamicGeometry
{
    std::uintptr_t context = 0, window = 0;
    std::uint64_t depthWidth = 0, motionWidth = 0;
    unsigned depthHeight = 0, motionHeight = 0;
    unsigned depthLeft = 0, depthTop = 0, motionLeft = 0, motionTop = 0;
    unsigned outputWidth = 0, outputHeight = 0;
    bool fullscreen = false;
    int maximumInterpolations = 0; // The user's bound, distinct from an automatic accepted step.
    bool operator==(const DynamicGeometry&) const = default;
};

struct DynamicInput
{
    bool fresh = false, resetAll = false, resetTiming = false, background = false;
    unsigned sdkQueuedFrames = 0;
    std::uint64_t epoch = 0, serial = 0;
};

// One bounded control input, fed by the already existing SDK status query.
// It has no log, history ring, GPU queries, file work or telemetry dependency.
// UI/recorder disable does not stop it. Collection stops when Dynamic MFG is off.
class DynamicSamples
{
    mutable std::mutex mutex_;
    std::uint64_t epoch_ = 1, serial_ = 0, completed_ = 0, consumed_ = 0;
    std::uintptr_t context_ = 0;
    int accepted_ = -1;
    bool generation_ = false, collecting_ = false, background_ = false;
    bool resetAll_ = true, resetTiming_ = false;
    unsigned warmup_ = 0;
    std::optional<DynamicGeometry> geometry_;
    double lastCompletedAt_ = -1;
    struct Observation { PresentTicket ticket; double at; unsigned queued; bool valid; };
    std::optional<Observation> latest_;

    void NewEpoch(bool hard, unsigned warmup)
    {
        if (++epoch_ == 0) ++epoch_;
        latest_.reset(); completed_ = consumed_ = 0; lastCompletedAt_ = -1;
        warmup_ = warmup;
        resetAll_ = resetAll_ || hard;
    }
    bool MatchesLocked(const PresentTicket& ticket) const
    {
        return ticket.context && ticket.serial && ticket.epoch == epoch_ && ticket.context == context_ &&
               ticket.acceptedInterpolations == accepted_ && ticket.generationEnabled == generation_;
    }

  public:
    static constexpr double MaximumAgeMs = 2000.0;
    static constexpr unsigned CountTransitionPresents = 3;

    void Reset()
    {
        std::lock_guard lock(mutex_);
        context_ = 0; accepted_ = -1; generation_ = false;
        collecting_ = background_ = false; geometry_.reset(); resetTiming_ = false;
        NewEpoch(true, 0);
    }
    void SetCollecting(bool enabled)
    {
        std::lock_guard lock(mutex_);
        if (collecting_ == enabled) return;
        collecting_ = enabled;
        NewEpoch(true, CountTransitionPresents);
    }
    void SetGeometry(const DynamicGeometry& value)
    {
        std::lock_guard lock(mutex_);
        if (geometry_ && *geometry_ == value) return;
        geometry_ = value;
        NewEpoch(true, CountTransitionPresents);
    }
    // 1 foreground, 0 background/minimized, -1 unknown. Unknown never resumes
    // a window already known to be in the background.
    bool SetFocus(int focus)
    {
        std::lock_guard lock(mutex_);
        const bool background = focus == 0 || (focus < 0 && background_);
        if (background != background_) {
            background_ = background;
            NewEpoch(true, CountTransitionPresents);
        }
        return background_;
    }
    PresentTicket Capture(std::uintptr_t context, int acceptedInterpolations, bool generationEnabled)
    {
        std::lock_guard lock(mutex_);
        const bool contextChanged = context_ != context;
        if (contextChanged || accepted_ != acceptedInterpolations || generation_ != generationEnabled) {
            context_ = context; accepted_ = acceptedInterpolations; generation_ = generationEnabled;
            NewEpoch(contextChanged, CountTransitionPresents);
        }
        if (++serial_ == 0) ++serial_;
        return {epoch_, serial_, context_, accepted_, generation_};
    }
    bool Matches(const PresentTicket& ticket) const
    {
        std::lock_guard lock(mutex_);
        return MatchesLocked(ticket);
    }
    bool Publish(const PresentTicket& ticket, double now, bool presentOk, bool queryOk, unsigned frames,
                 bool sdkEnabled, bool generationOk)
    {
        std::lock_guard lock(mutex_);
        if (!MatchesLocked(ticket) || ticket.serial <= completed_) return false;
        completed_ = ticket.serial;
        if (!collecting_ || background_) return true;
        const bool timeOk = DynamicFinite(now) && now >= 0;
        const bool gap = timeOk && lastCompletedAt_ >= 0 &&
                         (now < lastCompletedAt_ || now - lastCompletedAt_ > MaximumAgeMs);
        if (gap) resetTiming_ = true;
        lastCompletedAt_ = timeOk ? now : -1;
        const auto maximumQueued = ticket.generationEnabled ? ticket.acceptedInterpolations + 1 : 1;
        const bool valid = timeOk && !gap && presentOk && queryOk && generationOk &&
                           ticket.acceptedInterpolations >= 1 && ticket.acceptedInterpolations <= 5 &&
                           sdkEnabled == ticket.generationEnabled && frames <= unsigned(maximumQueued);
        if (valid && warmup_ > 0) {
            --warmup_;
            latest_.reset();
            return true;
        }
        latest_ = Observation{ticket, now, frames, valid};
        return true;
    }
    DynamicInput Take(double now)
    {
        std::lock_guard lock(mutex_);
        DynamicInput out;
        out.epoch = epoch_;
        out.background = background_;
        out.resetAll = std::exchange(resetAll_, false);
        out.resetTiming = std::exchange(resetTiming_, false);
        if (!collecting_ || background_ || !latest_) return out;
        if (!DynamicFinite(now) || !DynamicFinite(latest_->at) || now < latest_->at ||
            now - latest_->at > MaximumAgeMs) {
            latest_.reset(); out.resetTiming = true;
            return out;
        }
        if (latest_->ticket.serial <= consumed_) return out;
        consumed_ = latest_->ticket.serial;
        out.serial = consumed_;
        if (!latest_->valid) { out.resetTiming = true; return out; }
        out.fresh = true;
        out.sdkQueuedFrames = latest_->queued; // Successful zero stays a known zero.
        return out;
    }
};
} // namespace xefg
