#pragma once
#include <cstdint>
#include <limits>
#include <mutex>
#include <unordered_map>

namespace DlssNr::Backend::MochiRoute
{
enum class Adapter : std::uint8_t { Off, Compatibility, Native };

// CPU admission is linearized with transitions. GPU retirement is an explicit
// external proof; neither elapsed time nor the CPU lease count substitutes for
// it. This gate is shared by all custom source adapters in the host process.
class Gate
{
    mutable std::mutex mutex_;
    Adapter requested_ = Adapter::Off;
    std::uint64_t revision_ = 0, epoch_ = 0, compatibilityLeases_ = 0;
    bool published_ = false, exhausted_ = false;
    struct FrameOwner { std::uint64_t serial=0, calls=0; bool retired=false; };
    std::unordered_map<std::uintptr_t,FrameOwner> frameOwners_;
    bool frameFailure_=false;
    bool FramesRetiredLocked() const
    {
        if(frameFailure_)return false;
        for(const auto& [id,owner]:frameOwners_)if(owner.calls || !owner.retired)return false;
        return true;
    }
  public:
    std::uint64_t Request(Adapter adapter, std::uint64_t revision)
    {
        std::lock_guard lock(mutex_);
        if (requested_ == adapter && revision_ == revision && epoch_) return epoch_;
        published_ = false; // closes admission before the transition is visible
        requested_ = adapter;
        revision_ = revision;
        if (epoch_ == std::numeric_limits<std::uint64_t>::max()) {
            exhausted_ = true;
            return 0;
        }
        return ++epoch_;
    }

    bool Publish(std::uint64_t epoch, bool compatibilityGpuDrained, bool nativeGpuDrained)
    {
        std::lock_guard lock(mutex_);
        if (exhausted_ || !epoch || epoch != epoch_) return false;
        if (published_) return true;
        if (compatibilityLeases_ || !compatibilityGpuDrained || !nativeGpuDrained) return false;
        if (requested_==Adapter::Native && !FramesRetiredLocked()) return false;
        published_ = true;
        return true;
    }

    bool Published(Adapter adapter, std::uint64_t epoch) const
    {
        std::lock_guard lock(mutex_);
        return published_ && !exhausted_ && requested_ == adapter && epoch_ == epoch;
    }

    bool Matches(Adapter adapter, std::uint64_t epoch) const
    {
        std::lock_guard lock(mutex_);
        return !exhausted_ && epoch && requested_ == adapter && epoch_ == epoch;
    }

    bool AcquireCompatibility()
    {
        std::lock_guard lock(mutex_);
        if (!published_ || exhausted_ || requested_ != Adapter::Compatibility ||
            compatibilityLeases_ == std::numeric_limits<std::uint64_t>::max()) return false;
        ++compatibilityLeases_;
        return true;
    }

    void ReleaseCompatibility()
    {
        std::lock_guard lock(mutex_);
        if (compatibilityLeases_) --compatibilityLeases_;
    }

    std::uint64_t CompatibilityLeases() const
    {
        std::lock_guard lock(mutex_);
        return compatibilityLeases_;
    }

    // These are observations at the existing frame-owner boundary, not new
    // provider lifecycle calls. A merely unpublished owner may still be draining
    // or preparing; only its final Off/retired acknowledgment permits Native.
    std::uint64_t EnterFrame(std::uintptr_t id) noexcept
    {
        try {
            std::lock_guard lock(mutex_);
            auto& owner=frameOwners_[id];
            if(!id || owner.serial==UINT64_MAX || owner.calls==UINT64_MAX) {
                frameFailure_=true;return 0;
            }
            owner.retired=false;++owner.calls;return ++owner.serial;
        } catch(...) { std::lock_guard lock(mutex_);frameFailure_=true;return 0; }
    }
    void ExitFrame(std::uintptr_t id,std::uint64_t serial,bool retired) noexcept
    {
        std::lock_guard lock(mutex_);
        auto it=frameOwners_.find(id);
        if(!serial || it==frameOwners_.end() || !it->second.calls) {frameFailure_=true;return;}
        auto& owner=it->second;--owner.calls;
        // A late old acknowledgment cannot erase a newer source's obligation.
        // Any observed live owner remains a blocker, including an outer call
        // that resumed work after a nested retirement poll.
        if(!retired)owner.retired=false;
        else if(serial==owner.serial)owner.retired=true;
    }
    bool FrameOwnersRetired() const
    {
        std::lock_guard lock(mutex_);return FramesRetiredLocked();
    }
};
}
