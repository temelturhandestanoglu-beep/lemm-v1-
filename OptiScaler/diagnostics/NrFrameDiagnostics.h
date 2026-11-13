#pragma once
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
enum class Phase {Record,Submit};
enum class Guide {Unknown,Missing,ExtentInvalid,ExtentValid};
enum class Reason {Unclassified,Exiting,AlreadyReplaced,DuplicateStage,RuntimeUnavailable,Disabled,InvalidInput,
    NonAmd,QueueUnavailable,HookUnavailable,ForeignDevice,SubrectUnsupported,Settling,Warming,Stall,
    Diagnostic,StageDiagnosticUnsupported,SlotsUnavailable,RecordFailed,Prepared,SubmissionUnavailable,
    ModelDisabled,EpochChanged,ProofUnavailable,ResultUnavailable,Admitted,SubmissionFailed};
enum Reset : unsigned {None=0,Source=1,StageGap=2,Resolution=4,Subrect=8,Foveation=16,HostSettings=32};
struct Event {
    std::uint64_t frame=0,stream=0,runtimeFrame=0;
    Phase phase=Phase::Record;
    Reason reason=Reason::Unclassified;
    Guide depth=Guide::Unknown,motion=Guide::Unknown;
    unsigned reset=Reset::None;
    bool sourceResetKnown=false;
    std::optional<std::uint64_t> ageMs,observationAgeMs;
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
        "model_disabled","epoch_changed","proof_unavailable","result_unavailable","admitted","submission_failed"};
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
inline std::string Format(const Event& e){
    std::ostringstream s;
    s<<"NR_FRAME frame="<<e.frame<<" phase="<<(e.phase==Phase::Record?"record":"submit")
     <<" stream="<<e.stream<<" runtime_frame=";
    if(e.runtimeFrame)s<<e.runtimeFrame;else s<<"unknown";
    s<<" reason="<<Name(e.reason)<<" reset_mask="<<e.reset
     <<" source_reset="<<(e.sourceResetKnown?((e.reset&Source)?"yes":"no"):"unknown")
     <<" depth="<<Name(e.depth)<<" motion="<<Name(e.motion)
     <<" guide_freshness=unknown guide_state=unverified result_age_ms=";
    if(e.ageMs)s<<*e.ageMs;else s<<"unknown";
    s<<" cpu_observation_age_ms=";
    if(e.observationAgeMs)s<<*e.observationAgeMs;else s<<"unknown";
    s<<" gpu_completion=unknown";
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
    std::array<Event,Capacity> events_{};
    std::size_t count_=0,budget_=0;
    std::uint64_t window_=0;
    bool started_=false;
    std::mutex mutex_;
    std::atomic<std::uint64_t> dropped_{0};
public:
    bool TryPush(const Event& event,std::uint64_t now){
        std::unique_lock lock(mutex_,std::try_to_lock);
        if(!lock.owns_lock()){++dropped_;return false;}
        if(!started_ || now<window_ || now-window_>=1000){window_=now;budget_=0;started_=true;}
        if(count_==Capacity || budget_==PerSecond){++dropped_;return false;}
        events_[count_++]=event;++budget_;return true;
    }
    std::uint64_t Dropped() const{return dropped_.load(std::memory_order_relaxed);}
    template<class Consume> void Drain(Consume consume){
        std::array<Event,Capacity> copy;std::size_t count;
        {std::lock_guard lock(mutex_);count=count_;for(std::size_t i=0;i<count;++i)copy[i]=events_[i];count_=0;}
        for(std::size_t i=0;i<count;++i)consume(copy[i]);
    }
};
}
