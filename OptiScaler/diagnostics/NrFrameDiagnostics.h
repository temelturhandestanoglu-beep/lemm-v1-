#pragma once
#include "FaultEvidenceOperations.h"
#include <array>
#include <atomic>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <string_view>
#include <mutex>
#include <optional>
#include <sstream>
#include <string>
namespace Lemmylevni::NrDiagnostics {
enum class Phase {Record,Submit,Complete};
enum class Guide {Unknown,Missing,ExtentInvalid,ExtentValid};
enum class Reason {Unclassified,Exiting,AlreadyReplaced,DuplicateStage,RuntimeUnavailable,Disabled,InvalidInput,
    NonAmd,QueueUnavailable,HookUnavailable,ForeignDevice,SubrectUnsupported,Settling,Warming,Stall,
    Diagnostic,StageDiagnosticUnsupported,SlotsUnavailable,RecordFailed,Prepared,SubmissionUnavailable,
    ModelDisabled,EpochChanged,ProofUnavailable,ResultUnavailable,Admitted,SubmissionFailed,GpuCompleted,PublicOutputRecorded};
enum Reset : unsigned {None=0,Source=1,StageGap=2,Resolution=4,Subrect=8,Foveation=16,HostSettings=32};
struct Event {
    std::uint64_t frame=0,stream=0,runtimeFrame=0,runtimeSession=0,runtimeJob=0,completionSerial=0,observedFrame=0;
    Phase phase=Phase::Record;
    Reason reason=Reason::Unclassified;
    Guide depth=Guide::Unknown,motion=Guide::Unknown;
    unsigned reset=Reset::None;
    bool sourceResetKnown=false,gpuCompleted=false,runtimeResetKnown=false;
    unsigned runtimeReset=0;
    std::optional<std::uint64_t> ageFrames;
    std::optional<bool> completedModelApplied;
    std::optional<std::uint64_t> ageMs,observationAgeMs;
    LmvEvidence::Correlation evidence{};
};
inline const char* Name(Guide guide){
    switch(guide){case Guide::Missing:return "missing";case Guide::ExtentInvalid:return "extent_invalid";
        case Guide::ExtentValid:return "extent_valid";default:return "unknown";}
}
inline const char* Name(Reason reason){
    static constexpr const char* names[]={"unclassified","exiting","already_replaced","duplicate_stage",
        "runtime_unavailable","disabled","invalid_input","non_amd","queue_unavailable","hook_unavailable",
        "foreign_device","subrect_unsupported","settling","warming","stall","diagnostic",
        "stage_diagnostic_unsupported","slots_unavailable","record_failed","prepared","submission_unavailable",
        "model_disabled","epoch_changed","proof_unavailable","result_unavailable","admitted","submission_failed","gpu_completed","public_output_recorded_model_unmeasured"};
    const auto index=static_cast<unsigned>(reason);return index<std::size(names)?names[index]:"unknown";
}
// Observation timestamp is a CPU enqueue observation, never GPU completion.
inline std::optional<std::uint64_t> ObservationAge(std::uint64_t now,std::uint64_t observed){
    if(!observed || now<observed)return {};
    return now-observed;
}
inline Guide ExtentValidity(bool present,std::uint64_t width,std::uint64_t height,
                            std::uint64_t requiredWidth,std::uint64_t requiredHeight){
    if(!present)return Guide::Missing;
    if(!requiredWidth || !requiredHeight)return Guide::Unknown;
    return width>=requiredWidth && height>=requiredHeight?Guide::ExtentValid:Guide::ExtentInvalid;
}
inline Reason ModelAdmission(bool apply,bool sameEpoch,bool proofValid){
    if(!apply)return Reason::ModelDisabled;
    if(!sameEpoch)return Reason::EpochChanged;
    if(!proofValid)return Reason::ProofUnavailable;
    return Reason::Admitted;
}
inline std::string RuntimeResetNames(unsigned mask){
    constexpr const char* names[]={"startup","host_api","host_frame","frame_gap","time_gap","extent",
        "pass_count","queue_switch","network_install","fallback","cancelled","no_motion","reno_stage"};
    if(!mask)return "none";
    std::string text;
    for(unsigned i=0;i<std::size(names);++i)if(mask&(1u<<i)){
        if(!text.empty())text+='|';
        text+=names[i];
    }
    if(mask&~((1u<<std::size(names))-1)){
        if(!text.empty())text+='|';
        text+="unknown_bits";
    }
    return text;
}
inline std::string Format(const Event& e){
    std::ostringstream s;
    s<<"NR_FRAME frame=";
    if(e.frame)s<<e.frame;else s<<"unknown";
    const auto identity=[&](std::uint64_t value){if(value)s<<value;else s<<"unknown";};
    s<<" phase="<<(e.phase==Phase::Record?"record":e.phase==Phase::Submit?"submit":"complete")<<" stream=";
    identity(e.stream);s<<" runtime_frame=";
    if(e.runtimeFrame)s<<e.runtimeFrame;else s<<"unknown";
    s<<" reason="<<Name(e.reason)<<" reset_mask="<<e.reset
     <<" source_reset="<<(e.sourceResetKnown?((e.reset&Source)?"yes":"no"):"unknown")
     <<" depth="<<Name(e.depth)<<" motion="<<Name(e.motion)
     <<" guide_freshness=unknown guide_state=unverified result_age_ms=";
    if(e.ageMs)s<<*e.ageMs;else s<<"unknown";
    s<<" cpu_observation_age_ms=";
    if(e.observationAgeMs)s<<*e.observationAgeMs;else s<<"unknown";
    s<<" gpu_completion="<<(e.gpuCompleted?"runtime_slot_fence":"unknown")
     <<" displayed=unknown runtime_session=";
    identity(e.runtimeSession);s<<" runtime_job=";identity(e.runtimeJob);
    s<<" completion_serial=";identity(e.completionSerial);s<<" observed_at_frame=";identity(e.observedFrame);
    s<<" completed_result_age_frames=";
    if(e.ageFrames)s<<*e.ageFrames;else s<<"unknown";
    s<<" age_frames_basis=local_input_attempts_at_fence_observation runtime_reset_mask=";
    if(e.runtimeResetKnown)s<<e.runtimeReset;else s<<"unknown";
    s<<" runtime_reset_reasons="<<(e.runtimeResetKnown?RuntimeResetNames(e.runtimeReset):"unknown")
     <<" completed_model_applied=";
    if(e.completedModelApplied)s<<(*e.completedModelApplied?"yes":"no");else s<<"unknown";
    return s.str();
}
// Worker-only sink: at most one current and one previous 4 MiB trace.
// Oversized batches and filesystem failures are dropped, never retried by rendering.
inline bool AppendBounded(const std::filesystem::path& path,std::string_view batch,
                          std::uintmax_t limit=4*1024*1024) noexcept {
    try {
        if(batch.size()>limit)return false;
        std::error_code error;
        const bool exists=std::filesystem::exists(path,error);
        if(error)return false;
        if(exists) {
            const auto size=std::filesystem::file_size(path,error);
            if(error)return false;
            if(size>limit-batch.size()) {
                auto previous=path;previous+=".previous";
                std::filesystem::remove(previous,error);
                if(error)return false;
                std::filesystem::rename(path,previous,error);
                if(error)return false;
            }
        }
        std::ofstream file(path,std::ios::binary|std::ios::app);
        if(!file)return false;
        file.write(batch.data(),static_cast<std::streamsize>(batch.size()));
        file.flush();
        return file.good();
    } catch(...) {return false;}
}
// Fixed storage, no allocation or waiting on the producer. Formatting and file
// I/O happen after Drain has released its short-lived lock, on a worker thread.
template<std::size_t Capacity=128,std::size_t PerSecond=16> class BoundedEvents {
    static_assert(Capacity>0 && PerSecond>=8);
    enum class Priority : unsigned {Normal,Failure,Reset,Completion};
    static constexpr std::array<std::size_t,4> limits_ {PerSecond/2,PerSecond/4,PerSecond/8,
        PerSecond-PerSecond/2-PerSecond/4-PerSecond/8};
    struct State {Reason reason=Reason::Unclassified;std::uint64_t reset=0;bool known=false;};
    std::array<State,3> observed_{};
    std::array<Event,Capacity> events_{};
    std::array<Priority,Capacity> priority_{};
    std::array<std::size_t,4> used_{};
    std::size_t count_=0;
    std::uint64_t window_=0;
    bool started_=false;
    std::mutex mutex_;
    std::atomic<std::uint64_t> dropped_{0};
    static bool Healthy(Reason reason){
        return reason==Reason::Prepared || reason==Reason::Admitted || reason==Reason::AlreadyReplaced ||
               reason==Reason::DuplicateStage || reason==Reason::Diagnostic || reason==Reason::GpuCompleted;
    }
public:
    bool TryPush(const Event& event,std::uint64_t now){
        std::unique_lock lock(mutex_,std::try_to_lock);
        if(!lock.owns_lock()){++dropped_;return false;}
        if(!started_ || now<window_ || now-window_>=1000){window_=now;used_={};started_=true;}
        const auto phase=static_cast<unsigned>(event.phase);
        auto& state=observed_[phase<observed_.size()?phase:0];
        const auto reset=std::uint64_t(event.reset) | (event.runtimeResetKnown?std::uint64_t(event.runtimeReset)<<32:0);
        Priority priority=Priority::Normal;
        if(event.phase==Phase::Complete)priority=Priority::Completion;
        else if((!Healthy(event.reason) && (!state.known || state.reason!=event.reason)) ||
                (Healthy(event.reason) && state.known && !Healthy(state.reason)))priority=Priority::Failure;
        else if(reset && reset!=state.reset)priority=Priority::Reset;
        // Track what was observed, independently of which samples fit. A
        // dropped reset=0 must still make the next reset a new transition.
        // Fixed per-phase state never grows with frame count or drop volume.
        state={event.reason,reset,true};
        auto charge=static_cast<unsigned>(priority);
        // Healthy steady-state cannot consume reserved transition budgets.
        // A critical sample may use spare normal budget after its reserve fills.
        if(used_[charge]>=limits_[charge]) {
            charge=0;
            if(used_[0]>=limits_[0]){++dropped_;return false;}
        }
        std::size_t slot=count_;
        if(count_==Capacity) {
            if(priority==Priority::Normal){++dropped_;return false;}
            slot=Capacity;
            for(std::size_t i=0;i<count_;++i)if(priority_[i]==Priority::Normal){slot=i;break;}
            if(slot==Capacity){++dropped_;return false;}
            ++dropped_; // critical event replaces a queued normal sample
        } else ++count_;
        events_[slot]=event;priority_[slot]=priority;++used_[charge];
        return true;
    }
    std::uint64_t Dropped() const{return dropped_.load(std::memory_order_relaxed);}
    template<class Consume> void Drain(Consume consume){
        std::array<Event,Capacity> copy;std::size_t count;
        {std::lock_guard lock(mutex_);count=count_;for(std::size_t i=0;i<count;++i)copy[i]=events_[i];count_=0;}
        for(std::size_t i=0;i<count;++i)consume(copy[i]);
    }
};
}
