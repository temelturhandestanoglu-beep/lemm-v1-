#pragma once
#include "MochizukiNrControls.h"
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <optional>
namespace MochizukiCompletion {
// Reasons are captured at the actual invalidation/request, not inferred from
// history consumption percentages. Multiple simultaneous causes remain visible.
enum Reset : uint32_t {Startup=1,HostCall=2,HostFrame=4,FrameGap=8,TimeGap=16,Extent=32,
    Passes=64,Queue=128,Network=256,Fallback=512,Cancelled=1024,NoMotion=2048,RenoInternal=4096};
class PendingReset {
    std::atomic<uint32_t> reasons_;
public:
    explicit PendingReset(uint32_t reasons=Startup):reasons_(reasons){}
    void Request(uint32_t reasons){reasons_.fetch_or(reasons);}
    uint32_t Take(){return reasons_.exchange(0);}
};
struct Identity {
    uint64_t session=0,job=0,frame=0,model=0,settings=0,serial=0;
    bool Prepared() const{return session && job && frame;}
    bool operator==(const Identity&)const=default;
};
struct Completion {Identity identity;uint32_t reset=0;bool applied=false;uint64_t observed=0;};
// No Vulkan calls or polling. The caller alone supplies real fence authority.
// A timeout/failed fence cannot promote a submitted job. Queries are irrelevant.
template<size_t Slots> class Telemetry {
    mutable std::mutex mutex_;
    std::array<std::optional<Completion>,Slots> pending_{};
    Identity prepared_{};uint32_t preparedReset_=0;bool resetApplied_=false;
    std::optional<Completion> completed_;
public:
    void Prepared(Identity identity,uint32_t reset,bool applied){
        std::lock_guard lock(mutex_);prepared_=identity;preparedReset_=reset;resetApplied_=applied;
    }
    void Submitted(size_t slot,Identity identity,uint32_t reset,bool applied){
        if(slot>=Slots || !identity.Prepared() || !identity.serial)return;
        std::lock_guard lock(mutex_);pending_[slot]=Completion{identity,reset,applied,0};
    }
    void Cancel(size_t slot){if(slot<Slots){std::lock_guard lock(mutex_);pending_[slot].reset();}}
    bool Complete(size_t slot,bool fenceSucceeded,uint64_t observedTick){
        if(slot>=Slots || !fenceSucceeded)return false;
        std::lock_guard lock(mutex_);
        if(!pending_[slot])return false;
        auto completion=*pending_[slot];pending_[slot].reset();
        if(completed_ && completion.identity.serial<=completed_->identity.serial)return false;
        completion.observed=observedTick;completed_=completion;return true;
    }
    void CopyTo(MochizukiNrInfo& info,bool deviceLost)const {
        std::lock_guard lock(mutex_);
        info.completion_flags=prepared_.Prepared()?MOCHIZUKI_NR_DIAGNOSTIC_PREPARED:0;
        if(resetApplied_)info.completion_flags|=MOCHIZUKI_NR_DIAGNOSTIC_PREPARED_RESET;
        info.prepared_reset_mask=preparedReset_;
        info.prepared_session=prepared_.session;info.prepared_job=prepared_.job;info.prepared_frame=prepared_.frame;
        info.prepared_model_generation=prepared_.model;info.prepared_settings_generation=prepared_.settings;
        if(!completed_ || deviceLost)return;
        const auto& c=*completed_;const auto& id=c.identity;
        info.completion_flags|=MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED;
        if(c.applied)info.completion_flags|=MOCHIZUKI_NR_DIAGNOSTIC_MODEL_APPLIED;
        info.completed_session=id.session;info.completed_job=id.job;info.completed_frame=id.frame;
        info.completed_serial=id.serial;info.completed_model_generation=id.model;
        info.completed_settings_generation=id.settings;info.completed_observed_tick=c.observed;
        info.completed_reset_mask=c.reset;
    }
};
}
