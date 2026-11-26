#pragma once
#include <framegen/lifecycle/FrameBundle.h>
#include <misc/GpuCopyRetirement103.h>
#include "../../external/nlohmann/json.hpp"
#include <windows.h>
#include <d3d12.h>
#include <atomic>
#include <mutex>
#include <cstdio>
#include <string>

// Observes the actual outer Present call. It is not an ETW adapter and cannot
// turn an SDK counter, a CPU return, or a nearby timestamp into display proof.
namespace Lemmylevni::Diagnostics::Frame103
{
struct Sample {
    FrameLifecycle::FrameBundle bundle{};
    FrameLifecycle::OwnerSnapshot owner{};
    std::uint64_t callSerial=0,start=0,end=0;
    std::uintptr_t chain=0,queue=0;
    std::uint32_t result=0,requested=0;
    std::string provider="unknown",fallback="input-unobserved";
    bool exact=false,stateValid=false,producerOrdered=false,producerCompleted=false,intentional=false;
    double durationUs=0;
};
inline std::atomic<std::uint64_t> callSequence{0};
inline std::mutex snapshotMutex;
inline Sample snapshot;
inline thread_local Sample* active=nullptr;
inline std::uint64_t Qpc(){LARGE_INTEGER q{};QueryPerformanceCounter(&q);return q.QuadPart;}
inline double Frequency(){static const double f=[] {LARGE_INTEGER q{};return QueryPerformanceFrequency(&q)?double(q.QuadPart):0.;}();return f;}
inline bool TraceEnabled(){static const bool enabled=[] {char value[4]{};return GetEnvironmentVariableA("LEMMYLEVNI_STABILITY_TRACE",value,sizeof(value))==1 && value[0]=='1';}();return enabled;}
inline std::string Address(std::uintptr_t value){char text[32]{};std::snprintf(text,sizeof(text),"0x%llx",static_cast<unsigned long long>(value));return text;}
inline nlohmann::ordered_json Json(const Sample& s)
{
    using J=nlohmann::ordered_json;
    const auto& f=s.bundle.identity;const auto& u=s.bundle.upstreamIdentity;
    const auto& r=s.bundle.Get(FrameLifecycle::ResourceRole::Motion);
    const auto copies=GpuCopyRetirement103::Status();
    return J{{"schema",1},{"pid",GetCurrentProcessId()},{"qpcStart",s.start},{"qpcEnd",s.end},
        {"sessionGeneration",f.sessionGeneration},{"swapchainGeneration",f.swapchainGeneration},
        {"renderFrameId",f.renderFrameId},{"presentId",f.presentId},{"viewportId",f.viewportId},
        {"upstreamSession",u.sessionGeneration},{"upstreamFrame",u.renderFrameId},{"upstreamPresent",u.presentId},
        {"callSerial",s.callSerial},{"swapchain",Address(s.chain)},{"owner",Address(s.owner.owner)},
        {"queue",Address(r.producerQueue?r.producerQueue:s.queue)},{"fence",Address(r.completionFence)},
        {"fenceValue",r.completionValue},{"resourceGeneration",r.resourceGeneration},
        {"descriptorGeneration",r.descriptorGeneration},{"tagQpc",r.tagQpc},{"presentQpc",s.bundle.presentQpc},
        {"provider",s.provider},{"exact",s.exact},{"stateValid",s.stateValid},
        {"stateEvidence",s.stateValid?"adapter-contract":"unknown"},
        {"producerOrdered",s.producerOrdered},{"producerCompleted",s.producerCompleted},
        {"fallbackReason",s.fallback},{"intentionalFallback",s.intentional},
        {"resetReason",static_cast<unsigned>(s.bundle.resetReason)},
        {"generatedRequested",s.requested},{"generatedCompleted",nullptr},
        {"displayedGenerated",nullptr},{"displayedReal",nullptr},{"etwPresentId",nullptr},
        {"presentResult",s.result},{"presentDurationUs",s.durationUs},
        {"copyMemory",J{{"scope","process-owned-copies"},{"bytes",copies.bytes},
            {"activeBytes",copies.activeBytes},{"retiredBytes",copies.retiredBytes},
            {"peakBytes",copies.peakBytes},{"peakRetiredBytes",copies.peakRetiredBytes},
            {"resourcesObserved",copies.resourcesObserved},{"replacementsPublished",copies.replacementsPublished},
            {"refusals",copies.refusals}}}};
}
inline Sample Read(){std::lock_guard lock(snapshotMutex);return snapshot;}
inline void Observe(const FrameLifecycle::FrameBundle& bundle,bool exact,bool stateValid,bool ordered,bool completed,
                    const char* fallback)
{
    if(!active || bundle.presentQpc<active->start || bundle.presentQpc>Qpc() || !bundle.identity.Valid())return;
    if(active->owner.session && (bundle.identity.sessionGeneration!=active->owner.session ||
        bundle.identity.swapchainGeneration!=active->owner.generation))return;
    active->bundle=bundle;active->exact=exact;active->stateValid=stateValid;
    active->producerOrdered=ordered;active->producerCompleted=completed;
    active->fallback=fallback?fallback:"";
    if(bundle.resetReason==FrameLifecycle::ResetReason::SceneCut){active->fallback="scene-cut";active->intentional=true;}
}
inline void Request(std::uint32_t count,ID3D12CommandQueue* queue)
{if(active){active->requested=count;active->queue=reinterpret_cast<std::uintptr_t>(queue);}}
class Call
{
    Sample sample;
    Sample* previous=nullptr;
    bool enabled=false,finished=false;
  public:
    Call(std::uintptr_t chain,bool probe,const char* provider):previous(active),enabled(!probe && !previous)
    {
        if(!enabled)return;
        sample.chain=chain;sample.provider=provider?provider:"unknown";
        sample.callSerial=++callSequence;sample.start=Qpc();
        if(const auto owner=FrameLifecycle::Owners().Snapshot(chain)){
            sample.owner=*owner;sample.bundle.identity.sessionGeneration=owner->session;
            sample.bundle.identity.swapchainGeneration=owner->generation;
        }
        // This is an observed native call ordinal, never a guessed engine token.
        // Unknown source render IDs remain zero and exact remains false.
        sample.bundle.identity.presentId=sample.callSerial;
        sample.bundle.upstreamIdentity=FrameLifecycle::ImportedFrame().value_or(FrameLifecycle::FrameIdentity{});
        active=&sample;
    }
    void Finish(HRESULT result)
    {
        if(!enabled || finished)return;
        finished=true;sample.end=Qpc();sample.result=static_cast<std::uint32_t>(result);
        if(const auto f=Frequency();f>0)sample.durationUs=(sample.end-sample.start)*1000000./f;
        {std::lock_guard lock(snapshotMutex);snapshot=sample;}
        if(TraceEnabled())try{LOG_INFO("LEMMYLEVNI_FRAME103 {}",Json(sample).dump());}catch(...){LOG_WARN("LEMMYLEVNI_FRAME103 encoding failed");}
    }
    ~Call(){if(enabled)active=previous;}
    Call(const Call&)=delete;
};
}
