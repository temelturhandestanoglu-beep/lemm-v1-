#pragma once

#include "BoilFilter.h"
#include <Logger.h>
#include <atomic>
#include <bit>
#include <cstdint>
#include <exception>
#include <memory>

namespace AmdPreSr
{
// Owned by the same renderer as the residual stabilizer. A game list can be submitted by another
// thread. Only the SR instance publishes its filter and it retains that object for process life.
class BoilPass
{
    ID3D12Device* const device; // The host retains the device throughout this object's lifetime.
    const bool tracked;
    std::unique_ptr<BoilFilter> filter;
    std::atomic<BoilFilter*> published { nullptr };
    float active = 0;
    bool changed = false, failed = false, ghostActive = false;
    struct GhostStats
    {
        unsigned calls = 0, eligible = 0, silver = 0, recorded = 0, history = 0, combined = 0, depth = 0;
    } stats;

  public:
    BoilPass(ID3D12Device* d, bool gameLists) : device(d), tracked(gameLists) {}

    float Strength(float request) const noexcept
    {
        // Reject non-finite values even with /fp:fast. A disabled pass cannot affect Frame Reuse.
        const auto bits = std::bit_cast<std::uint32_t>(request);
        return !failed && bits && bits <= 0x3f800000u ? request : 0.f;
    }

    bool Active() const noexcept { return active > 0.f || ghostActive; }
    bool Changed() const noexcept { return changed; }

    // Render thread only. Counts commands recorded, never GPU completion or changed pixels.
    void Observe503(bool enabled, bool eligible, bool confirmed, bool depth) noexcept
    {
        if (!enabled)
        {
            if (stats.calls)
                stats = {};
            return;
        }
        ++stats.calls;
        stats.eligible += eligible;
        stats.silver += confirmed;
        stats.depth += depth;
        const bool kept = ghostActive && filter->GhostHistory();
        stats.recorded += ghostActive;
        stats.history += kept;
        stats.combined += ghostActive && active > 0.f;
        if (stats.calls == 1 || (ghostActive && stats.recorded == 1) || (kept && stats.history == 1) ||
            stats.calls % 2048 == 0)
        {
            try
            {
                LOG_INFO("LemmyGhost503 path={} calls={} eligible={} silver={} recorded={} history={} with_boil={} depth={}",
                         tracked ? "SR" : "Present", stats.calls, stats.eligible, stats.silver, stats.recorded,
                         stats.history, stats.combined, stats.depth);
            }
            catch (...)
            {
                // Diagnostics must never interrupt a recorded list.
            }
        }
    }

    void Submitted(ID3D12CommandQueue* queue, UINT count, ID3D12CommandList* const* lists)
    {
        if (auto* pass = published.load(std::memory_order_acquire))
            pass->Submitted(queue, count, lists);
    }

    // May arrive on another thread in the SR bridge. Present serializes all access.
    void Invalidate()
    {
        if (auto* pass = tracked ? published.load(std::memory_order_acquire) : filter.get())
            pass->Invalidate();
    }

    // Present only, after the existing frame fence has completed.
    void Release()
    {
        if (!tracked)
        {
            stats = {};
            filter.reset();
            active = 0;
            changed = failed = ghostActive = false;
        }
    }

    void Idle()
    {
        changed = Active();
        active = 0;
        ghostActive = false;
        if (filter)
            filter->Idle();
    }

    ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd, const Frame& frame, ID3D12Resource* result,
                           bool continuous, float request, bool ghost = false)
    {
        const float strength = Strength(request);
        if (failed || (!(strength > 0.f) && !ghost) || !result || !cmd || !device || !frame.colour || !frame.motion ||
            !frame.fastMotionAvailable || frame.terminalImage)
        {
            Idle();
            return result;
        }
        try
        {
            if (!filter)
            {
                filter = std::make_unique<BoilFilter>(device, tracked);
                if (tracked)
                    published.store(filter.get(), std::memory_order_release);
            }
            const bool keep = continuous && active == strength && !frame.reset;
            const bool report = ghost && !filter->GhostFailed();
            auto* next = filter->Record(cmd, frame, result, keep, strength, ghost);
            if (report && filter->GhostFailed())
                LOG_WARN("Silver #503 disabled for this context after a D3D12 setup failure");
            if (next && next != result)
            {
                changed = active != strength || ghostActive != filter->GhostActive();
                ghostActive = filter->GhostActive();
                active = strength;
                return next;
            }
            // The GPU pass declines unsafe resources or busy descriptors without recording any work.
            changed = Active();
            active = 0;
            ghostActive = false;
            filter->Invalidate();
        }
        catch (const std::exception& e)
        {
            failed = true;
            Idle();
            LOG_WARN("NR temporal filter disabled for this context: {}", e.what());
        }
        return result;
    }
};
} // namespace AmdPreSr
