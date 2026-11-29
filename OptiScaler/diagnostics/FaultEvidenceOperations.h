#pragma once
#include "FaultEvidence.h"

namespace Lemmylevni::Diagnostics::FaultEvidence::Operations {
using namespace FaultEvidence;
using Site = SiteId;
inline thread_local const Correlation* boundKey = nullptr;
inline thread_local bool ownedKey=false;
inline Correlation Current() noexcept { return boundKey ? *boundKey : Correlation{}; }
// The value is owned by this scope, also when an inline worker runs on its scheduling thread.
class Context {
    Correlation key;
    const Correlation* previous;
    bool previousOwned;
public:
    explicit Context(Correlation value,bool owned=true) noexcept : key(value),previous(boundKey),previousOwned(ownedKey) {
        boundKey=&key;ownedKey=owned;
    }
    Context(const Context&)=delete;
    ~Context() { boundKey=previous;ownedKey=previousOwned; }
};
inline Details Object(const void* object) noexcept {
    Details d{}; if(object){d.valid=Details::Object;d.object=reinterpret_cast<uintptr_t>(object);} return d;
}
inline Details Role(uint64_t id) noexcept {Details d{};d.valid=Details::Role;d.role=id;return d;}
inline Details Value(uint64_t value) noexcept { Details d{};d.valid=Details::Observed;d.observed=value;return d; }
inline Details Model(uint64_t flags,uint64_t passes) noexcept {
    auto d=Value(passes);d.valid|=Details::Detail;d.detail=flags;return d;
}
template<class Fn> void Execute(Site site,const void* queue,Fn&& operation) {
    const auto d=Object(queue);Scope scope(site,EvidenceClass::QueueSubmission,Current(),d);
    operation();scope.Finish(Outcome::Returned);Observe(site,EventKind::Submitted,Current(),d);
}
inline Details Target(const void* object,uint64_t target) noexcept {
    auto d=Object(object);d.valid|=Details::Expected;d.expected=target;return d;
}
template<class Frame> Correlation LocalFrame(const Frame& frame,Correlation key) noexcept {
    // Local rendering identity never authenticates the bridge session, generation or host frame.
    if(frame.renderFrameId && !(key.valid&Correlation::Render)){key.valid|=Correlation::Render;key.render=frame.renderFrameId;}
    if(frame.presentId && !(key.valid&Correlation::Present)){key.valid|=Correlation::Present;key.present=frame.presentId;}
    if(frame.viewportId && !(key.valid&Correlation::Viewport)){key.valid|=Correlation::Viewport;key.viewport=frame.viewportId;}
    return key;
}
inline Correlation Source(Correlation key,uint64_t id,uint64_t generation) noexcept {
    if(id){key.valid|=Correlation::SourceIdentity;key.sourceIdentity=id;}
    if(generation){key.valid|=Correlation::SourceGeneration;key.sourceGeneration=generation;}
    return key;
}
template<class Fn> auto HResult(Site site,Fn&& operation,Details details={},EvidenceClass cls=EvidenceClass::ExternalSdk) {
    Scope scope(site,cls,Current(),details);
    const auto result=operation();
    scope.Returned(ResultDomain::HResult,uint32_t(result),int32_t(result)>=0);
    return result;
}
template<class Fn> auto Lookup(Site site,Fn&& operation,Details details={}) {
    Scope scope(site,EvidenceClass::ApplicationWork,Current(),details);
    const auto* value=operation();scope.Returned(ResultDomain::Boolean,value!=nullptr,value!=nullptr);return value;
}
inline Correlation Owner(Correlation key,uint64_t epoch) noexcept {
    if(epoch){key.ownerEpoch=epoch;key.valid|=Correlation::OwnerEpoch;}return key;
}
inline Correlation Request(Correlation key,uint64_t generation) noexcept {
    key.requestGeneration=generation;key.valid|=Correlation::RequestGeneration;return key;
}
template<class Fn> bool Boolean(Site site,Fn&& operation,EvidenceClass cls=EvidenceClass::ApplicationWork,Details details={}) {
    Scope scope(site,cls,Current(),details);
    const bool result=operation();scope.Returned(ResultDomain::Boolean,result,result);return result;
}
template<class Fn,class Predicate> auto Status(Site site,ResultDomain domain,Fn&& operation,Predicate&& classify,Details details={}) {
    Scope scope(site,EvidenceClass::ExternalSdk,Current(),details);
    const auto result=operation();scope.Finish(classify(result),domain,uint32_t(result));return result;
}
template<class Code,class Fn> auto ExactStatus(Site site,ResultDomain domain,Code success,Fn&& operation,Details d={}) {
    return Status(site,domain,operation,[success](auto rc){return rc==success?Outcome::Returned:Outcome::Failed;},d);
}
inline bool LockResult(Site site,const void* mutex,bool acquired) noexcept {
    // The surrounding scope owns blocked/unwound evidence. Successful short acquisitions need no history event.
    if(!acquired)Observe(site,EventKind::Transition,Current(),Object(mutex),Outcome::Deferred,ResultDomain::Boolean,0);
    return acquired;
}
template<class Fn> void Lock(Site site,const void* mutex,Fn&& operation) {
    Scope span(site,EvidenceClass::CpuLock,Current(),Object(mutex));operation();span.Finish(Outcome::Returned);
}
template<class Handle,class Fn,class Error> auto OpenFile(Site site,Handle invalid,Fn&& operation,Error&& lastError) {
    Scope scope(site,EvidenceClass::FileIo,Current());
    const auto handle=operation();
    if(handle==invalid){
        const auto error=lastError();
        scope.Finish(Outcome::Failed,ResultDomain::Win32,error);
    }else{
        const auto returned=Object(handle);
        scope.Finish(Outcome::Returned,ResultDomain::None,0,&returned);
    }
    return handle;
}
template<class Fn,class Error> auto WinBool(Site site,Fn&& operation,Error&& lastError) {
    Scope scope(site,EvidenceClass::FileIo,Current());
    const auto result=operation();Details d{};
    if(!result){d.valid=Details::AuxiliaryError;d.auxiliaryError=lastError();}
    scope.Returned(ResultDomain::Boolean,uint32_t(result),result!=0,&d);return result;
}
template<class Fn,class Error> auto Wait(Site site,Details details,Fn&& operation,Error&& lastError) {
    Scope scope(site,EvidenceClass::CpuWait,Current(),details);
    const auto result=operation();
    const auto raw=uint32_t(result);
    Details end{};
    if(raw==0xffffffffu){end.valid=Details::AuxiliaryError;end.auxiliaryError=lastError();}
    scope.Finish(raw==0xffffffffu?Outcome::Failed:raw==258?Outcome::Deferred:raw==0?Outcome::Returned:Outcome::NoResult,
                 ResultDomain::Win32Wait,raw,&end);
    return result;
}
template<class Queue,class Fence> auto Signal(Site site,Queue* queue,Fence* fence,uint64_t target) {
    auto details=Target(fence,target);details.valid|=Details::Role;details.role=reinterpret_cast<uintptr_t>(queue);
    return HResult(site,[&]{return queue->Signal(fence,target);},details,EvidenceClass::QueueSubmission);
}
template<class Fn> auto FenceRead(Site site,Details details,Fn&& operation) {
    Scope scope(site,EvidenceClass::GpuFence,Current(),details);
    const auto result=operation();const auto end=Value(result);
    scope.Finish(result==UINT64_MAX?Outcome::Failed:result>=details.expected?Outcome::Returned:Outcome::Deferred,
                 ResultDomain::None,0,&end);
    return result;
}
// Repeated identical producer decisions retain their first observation and every 64th repeat.
inline void Decision(Site site,const Correlation& key,Details d,Outcome outcome) noexcept {
    struct Sample {Site site{};bool seen{};Correlation key{};uint64_t reason{},phase{};Outcome outcome{};unsigned count{};};
    static thread_local Sample samples[4]{};
    auto& sample=samples[unsigned(site)%4];
    Correlation source=key;source.valid &= ~(Correlation::Render|Correlation::Frame|Correlation::Present);
    source.frame=source.render=source.present=0;
    if(sample.site==site && sample.seen && sample.reason==d.detail && sample.phase==d.phase && sample.outcome==outcome &&
       Wire::SameCorrelation(sample.key,source)){
        if((++sample.count%64)!=0)return;
    }else sample={site,true,source,d.detail,d.phase,outcome,0};
    Observe(site,outcome==Outcome::Failed?EventKind::Failure:EventKind::Transition,key,d,outcome);
}
inline void Milestone(Site site,EventKind kind,Details details={},Outcome outcome=Outcome::Returned) noexcept {
    Observe(site,kind,Current(),details,outcome);
}
} // namespace Lemmylevni::Diagnostics::FaultEvidence::Operations
namespace LmvEvidence = Lemmylevni::Diagnostics::FaultEvidence::Operations;
