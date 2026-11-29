#pragma once
#include "FaultEvidence.h"
#include <string_view>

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
enum class DanielFileRole : uint64_t { GlobalSettings=1, GameIni=2 };
// FNV-1a-64 of the exact target path in UTF-16LE, independent of host wchar_t width.
inline Details DanielFileTarget(DanielFileRole role,std::u16string_view path) noexcept {
    auto d=Role(static_cast<uint64_t>(role));
    uint64_t hash=14695981039346656037ull;
    for(char16_t unit:path){
        hash=(hash^uint8_t(unit))*1099511628211ull;
        hash=(hash^uint8_t(unit>>8))*1099511628211ull;
    }
    d.valid|=Details::Object;d.object=hash;return d;
}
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
// OwnedMutex::getOwner() is an operation label. Only the acquiring thread may
// borrow label 2, and only a lease that actually acquired it can release it.
template<class Feature>
class PresentMutexLease
{
    static constexpr uint32_t operation = 2;
    Feature* owner = nullptr;
    Span held{};
    int exceptions = 0;

    void Acquired(Feature* feature) noexcept
    {
        owner = feature;
        auto d = Object(&feature->Mutex);
        d.valid |= Details::Role;
        d.role = operation;
        held = Begin(Site::FgLockHeld, EvidenceClass::CpuLock, Current(), d);
        if (held.invocation) exceptions = Adapter::countExceptions.load()();
    }

public:
    PresentMutexLease() = default;
    PresentMutexLease(const PresentMutexLease&) = delete;
    PresentMutexLease& operator=(const PresentMutexLease&) = delete;
    ~PresentMutexLease() { Release(); }

    bool LockOrBorrow(Feature* feature)
    {
        if (feature->Mutex.isOwnedByCurrentThread())
            return feature->Mutex.getOwner() == operation;
        Lock(Site::FgLock, &feature->Mutex, [&] { feature->Mutex.lock(operation); });
        Acquired(feature);
        return true;
    }

    bool TryLock(Feature* feature)
    {
        if (!LockResult(Site::FgLock, &feature->Mutex, feature->Mutex.try_lock(operation)))
            return false;
        Acquired(feature);
        return true;
    }

    Feature* Owner() const noexcept { return owner; }

    void Release() noexcept
    {
        if (!owner) return;
        // Publish the end before unlock can admit another thread on this mutex.
        if (held.invocation)
            End(held, Adapter::countExceptions.load()() > exceptions ? Outcome::Unwound : Outcome::Returned);
        owner->Mutex.unlockThis(operation);
        owner = nullptr;
    }
};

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
template<class Fn,class Error> auto WinBool(Site site,Fn&& operation,Error&& lastError,Details details={}) {
    Scope scope(site,EvidenceClass::FileIo,Current(),details);
    const auto result=operation();Details d{};
    if(!result){d.valid=Details::AuxiliaryError;d.auxiliaryError=lastError();}
    scope.Returned(ResultDomain::Boolean,uint32_t(result),result!=0,&d);return result;
}
inline Outcome WaitOutcome(uint32_t result) noexcept {
    if(result==0xffffffffu)return Outcome::Failed;
    if(result==258)return Outcome::Deferred;
    return result==0?Outcome::Returned:Outcome::NoResult;
}
template<class Fn,class Error> auto Wait(Site site,Details details,Fn&& operation,Error&& lastError) {
    Scope scope(site,EvidenceClass::CpuWait,Current(),details);
    const auto result=operation();
    const auto raw=uint32_t(result);
    Details end{};
    if(raw==0xffffffffu){end.valid=Details::AuxiliaryError;end.auxiliaryError=lastError();}
    scope.Finish(WaitOutcome(raw),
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
// One cell for each sampled production site. Equal decisions at different sites on the same thread never collide.
inline void Decision(Site site,const Correlation& key,Details d,Outcome outcome) noexcept {
    if(Availability()!=RecorderStatus::Ready)return;
    struct Sample {bool seen{};Correlation key{};uint64_t reason{},phase{};Outcome outcome{};uint32_t fields{};unsigned repeats{};};
    static thread_local Sample samples[7]{};
    unsigned index;
    switch(site){
    case Site::GuideProofDecision:index=0;break;
    case Site::GuideExportDecision:index=1;break;
    case Site::NrTypedDecision:index=2;break;
    case Site::DanielReceipt:index=3;break;
    case Site::DanielPresentReceipt:index=4;break;
    case Site::DanielPreSrReceipt:index=5;break;
    case Site::PreSrSubmitDecision:index=6;break;
    default:return;
    }
    auto& sample=samples[index];
    Correlation source=key;source.valid &= ~(Correlation::Render|Correlation::Frame|Correlation::Present|Correlation::Job);
    source.frame=source.render=source.present=source.job=0;
    const auto fields=d.valid&(Details::Phase|Details::Detail);
    if(sample.seen && sample.fields==fields && sample.reason==d.detail && sample.phase==d.phase && sample.outcome==outcome &&
       Wire::SameCorrelation(sample.key,source) && sample.repeats<63){
        ++sample.repeats;
        return;
    }
    if(sample.repeats){
        auto summary=Value(sample.repeats);
        summary.valid|=Details::Role|sample.fields;
        summary.role=unsigned(site);summary.detail=sample.reason;summary.phase=sample.phase;
        Observe(Site::DecisionSamples,EventKind::Transition,sample.key,summary);
    }
    sample={true,source,d.detail,d.phase,outcome,fields,0};
    Observe(site,outcome==Outcome::Failed?EventKind::Failure:EventKind::Transition,key,d,outcome);
}
// The enum describes the first failing predicate, in the caller's existing short-circuit order.
enum class ReceiptCheck : uint32_t {
    ObserveStatus=1,Module=2,Cookie=3,Context=4,List=5,Queue=6,Caller=7,Width=8,Height=9,
    LastResult=10,Copy=11,Identity=12,Recorded=13,Submitted=14,
    RequestKind=16,RequestGeneration=17,SessionEpoch=18,OwnerEpoch=19,Draining=20,PoolBegin=21
};
inline bool Eligible(Site site,ReceiptCheck reason,bool accepted,Details d={}) noexcept {
    if(!accepted){
        d.valid|=Details::Detail;d.detail=unsigned(reason);
        Decision(site,Current(),d,Outcome::Failed);
    }
    return accepted;
}
inline bool Equal(Site site,ReceiptCheck reason,uint64_t expected,uint64_t observed) noexcept {
    if(expected==observed)return true;
    auto d=Value(observed);d.valid|=Details::Expected;d.expected=expected;
    return Eligible(site,reason,false,d);
}
template<class Request> bool SameRequest(const Request& captured,const Request& current) noexcept {
    return Equal(Site::PreSrSubmitDecision,ReceiptCheck::RequestKind,unsigned(captured.kind),unsigned(current.kind)) &&
        Equal(Site::PreSrSubmitDecision,ReceiptCheck::RequestGeneration,captured.generation,current.generation);
}
inline void Milestone(Site site,EventKind kind,Details details={},Outcome outcome=Outcome::Returned) noexcept {
    Observe(site,kind,Current(),details,outcome);
}
} // namespace Lemmylevni::Diagnostics::FaultEvidence::Operations
namespace LmvEvidence = Lemmylevni::Diagnostics::FaultEvidence::Operations;
