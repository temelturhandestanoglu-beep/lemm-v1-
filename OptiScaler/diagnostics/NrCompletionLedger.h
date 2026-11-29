#pragma once
#include "NrFrameDiagnostics.h"
#include "FaultEvidenceOperations.h"
#include "../dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include <array>
namespace Lemmylevni::NrDiagnostics {
// Used under the bridge frameMutex. Bounded identity mapping; an evicted or
// foreign identity yields unknown age rather than a fabricated zero.
template<size_t Capacity=128> class CompletionLedger {
    struct Entry {uint64_t session=0,job=0,runtimeFrame=0,model=0,settings=0,serial=0;Event event;LmvEvidence::Correlation hostKey{};};
    std::array<Entry,Capacity> entries_{};size_t next_=0;
    uint64_t lastSession_=0,lastCompleted_=0;
public:
    bool Remember(const MochizukiNrInfo& info,uint64_t frame,uint64_t localSerial,const Event& event,LmvEvidence::Correlation hostKey={}){
        if(info.struct_size<MOCHIZUKI_NR_INFO_COMPLETION_BYTES ||
           !(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_PREPARED) || !info.prepared_session ||
           !info.prepared_job || !info.prepared_frame)return false;
        auto& e=entries_[next_++%Capacity];
        e={info.prepared_session,info.prepared_job,info.prepared_frame,info.prepared_model_generation,
           info.prepared_settings_generation,localSerial,event,hostKey};e.event.frame=frame;
        return true;
    }
    std::optional<Event> Observe(const MochizukiNrInfo& info,uint64_t currentSerial,uint64_t observedFrame){
        if(info.struct_size<MOCHIZUKI_NR_INFO_COMPLETION_BYTES ||
           !(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED) || !info.completed_session ||
           !info.completed_job || !info.completed_frame || !info.completed_serial)return {};
        if(lastSession_==info.completed_session && lastCompleted_>=info.completed_serial)return {};
        lastSession_=info.completed_session;lastCompleted_=info.completed_serial;
        Event event;LmvEvidence::Correlation key{};
        for(const auto& e:entries_)if(e.session==info.completed_session && e.job==info.completed_job &&
            e.runtimeFrame==info.completed_frame && e.model==info.completed_model_generation &&
            e.settings==info.completed_settings_generation){
            event=e.event;key=e.hostKey;
            if(currentSerial>=e.serial)event.ageFrames=currentSerial-e.serial;
            break;
        }
        event.completedModelApplied=(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_MODEL_APPLIED)!=0;
        event.phase=Phase::Complete;event.reason=Reason::GpuCompleted;event.gpuCompleted=true;
        event.runtimeFrame=info.completed_frame;event.runtimeSession=info.completed_session;
        event.runtimeJob=info.completed_job;event.completionSerial=info.completed_serial;
        event.observedFrame=observedFrame;event.runtimeResetKnown=true;event.runtimeReset=info.completed_reset_mask;
        key.job=info.completed_job;key.valid|=LmvEvidence::Correlation::Job;
        // These identifiers belong to the runtime. A matched entry alone supplies a host key.
        LmvEvidence::Details d{};d.valid=d.Expected|d.Observed|d.Detail|d.Phase|d.Role;
        d.expected=info.completed_settings_generation;d.observed=info.completed_model_generation;
        d.detail=info.completed_serial;d.phase=info.completed_frame;d.role=info.completed_session;
        LmvEvidence::Observe(LmvEvidence::Site::MochiCompletion,LmvEvidence::EventKind::Completed,key,d);
        return event;
    }
};
}
