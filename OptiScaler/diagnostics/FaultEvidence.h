#pragma once
#include "FaultEvidenceState.h"
#include <exception>

namespace Lemmylevni::Diagnostics::FaultEvidence
{
enum class RecorderStatus : uint32_t { Uninitialized,Initializing,Ready,Unavailable,Stopped,MappingFault };
namespace Adapter
{
// An uninstalled adapter needs no core object file (including in x86 proxies).
enum class Action { Begin,End,Observe,Snapshot };
struct Call {
    Action action{}; SiteId site{}; EvidenceClass evidence{}; EventKind kind{};
    const Correlation* correlation{}; const Details* details{}; Outcome outcome{}; ResultDomain domain{};
    uint64_t raw{}; Span span{}; Snapshot* snapshot{}; bool copied{};
};
using Dispatch=void(*)(Call&) noexcept;
inline std::atomic<RecorderStatus> status{RecorderStatus::Uninitialized};
inline std::atomic<Dispatch> dispatch{nullptr};
using CountExceptions=int(*)() noexcept;
inline std::atomic<CountExceptions> countExceptions{std::uncaught_exceptions};
inline std::atomic<const wchar_t*> path{L""};
inline std::atomic<bool> retentionIncomplete{false};
inline std::atomic<uint32_t> bindingState{0}; // 0 empty, 1 filling, 2 authenticated
inline uint64_t boundSession{};
inline uint32_t boundParent{};
inline std::atomic<bool> bindingEmitted{false};

// Parentage is thread-local and lexical. Explicit cross-thread scheduling copies Correlation.
struct Parents {
    Span chain[64]{}; uint32_t count{};
    bool Active(const Wire::Mapping& m,Span s,uint32_t thread) const noexcept {
        const auto& live=m.live[s.slot];
        const auto tag=live.published.load(std::memory_order_acquire);
        return (tag>>1)==s.invocation && live.publicationCheck.load(std::memory_order_acquire)==tag &&
            live.bank[tag&1][2].load(std::memory_order_acquire)==thread &&
            m.liveOwner[s.slot].load(std::memory_order_acquire)==s.invocation;
    }
    uint32_t Current(const Wire::Mapping& m,uint32_t thread) noexcept {
        while(count && !Active(m,chain[count-1],thread)) --count;
        return count?chain[count-1].invocation:0;
    }
    void Push(Wire::Mapping& m,Span span,uint32_t thread) noexcept {
        if(!span.invocation) return;
        if(count==64){
            unsigned kept=0;
            for(unsigned i=0;i<count;++i) if(Active(m,chain[i],thread)) chain[kept++]=chain[i];
            count=kept;
        }
        if(count==64){ Wire::Drop(m,Wire::Inconsistent); count=0; }
        chain[count++]=span;
    }
    void Remove(uint32_t token) noexcept {
        for(unsigned i=count;i>0;--i) if(chain[i-1].invocation==token){
            for(unsigned j=i;j<count;++j) chain[j-1]=chain[j];
            --count; return;
        }
    }
};
inline thread_local Parents parents{};

inline void RecordCall(Wire::Mapping& m,Call& call,uint32_t thread,uint64_t now) noexcept {
    if((call.action==Action::Begin || call.action==Action::Observe) && (!now || !thread)){ Wire::Drop(m,Wire::Inconsistent); return; }
    switch(call.action){
    case Action::Begin:
        call.span=Wire::Start(m,call.site,call.evidence,*call.correlation,*call.details,thread,now,parents.Current(m,thread));
        parents.Push(m,call.span,thread);
        break;
    case Action::End:
        if(!thread) Wire::Drop(m,Wire::Inconsistent);
        Wire::Finish(m,call.span,call.outcome,call.domain,call.raw,call.details,now);
        break;
    case Action::Observe: Wire::Event(m,call.site,call.kind,*call.correlation,*call.details,call.outcome,call.domain,call.raw,thread,now,parents.Current(m,thread)); break;
    case Action::Snapshot: call.copied=Wire::SnapshotInto(m,*call.snapshot); break;
    }
}
inline bool InPageAddress(uint32_t code,uint32_t parameters,uintptr_t address,uintptr_t base) noexcept {
    return code==0xc0000006 && parameters>=3 && base && address>=base && address-base<sizeof(Wire::Mapping);
}
template<class Primary,class Fallback> inline bool TryDirectories(Primary primary,Fallback fallback){
    return status.load()==RecorderStatus::Initializing && (primary() || (status.load()==RecorderStatus::Initializing && fallback()));
}

inline bool Invoke(Call& c) noexcept {
    if(status.load(std::memory_order_acquire)!=RecorderStatus::Ready) return false;
    auto fn=dispatch.load(std::memory_order_acquire);
    if(!fn) return false;
    fn(c); return true;
}
inline bool Arm() noexcept {
    auto prior=RecorderStatus::Uninitialized;
    return status.compare_exchange_strong(prior,RecorderStatus::Initializing);
}
inline void ReplayBinding() noexcept;
inline void Ready(Dispatch fn,CountExceptions count=std::uncaught_exceptions) noexcept {
    countExceptions.store(count,std::memory_order_release);
    dispatch.store(fn,std::memory_order_release);
    auto prior=RecorderStatus::Initializing;
    if(status.compare_exchange_strong(prior,RecorderStatus::Ready)) ReplayBinding();
}
}
inline Span Begin(SiteId site,EvidenceClass cls,const Correlation& c={},const Details& d={}) noexcept {
    Adapter::Call call{}; call.action=Adapter::Action::Begin; call.site=site; call.evidence=cls;
    call.correlation=&c; call.details=&d;
    Adapter::Invoke(call);
    return call.span;
}
inline void End(Span span,Outcome outcome,ResultDomain domain=ResultDomain::None,uint64_t raw=0,const Details* finalDetails=nullptr) noexcept {
    if(!span.invocation) return;
    Adapter::Call call{}; call.action=Adapter::Action::End; call.span=span;
    call.outcome=outcome; call.domain=domain; call.raw=raw; call.details=finalDetails;
    Adapter::Invoke(call); Adapter::parents.Remove(span.invocation);
}
inline void Observe(SiteId site,EventKind kind,const Correlation& c,const Details& d,Outcome outcome=Outcome::Returned,
                    ResultDomain domain=ResultDomain::None,uint64_t raw=0) noexcept {
    Adapter::Call call{}; call.action=Adapter::Action::Observe; call.site=site; call.kind=kind;
    call.correlation=&c; call.details=&d; call.outcome=outcome; call.domain=domain; call.raw=raw;
    Adapter::Invoke(call);
}
class Scope {
    Span span{};
    int exceptions{};
public:
    Scope(SiteId site,EvidenceClass cls,const Correlation& c={},const Details& d={}) noexcept
        : span(Begin(site,cls,c,d)), exceptions(span.invocation?Adapter::countExceptions.load()():0) {}
    Scope(const Scope&)=delete;
    Scope& operator=(const Scope&)=delete;
    void Finish(Outcome outcome,ResultDomain domain=ResultDomain::None,uint64_t raw=0,const Details* finalDetails=nullptr) noexcept {
        End(span,outcome,domain,raw,finalDetails); span={};
    }
    void Returned(ResultDomain domain,uint64_t raw,bool success,const Details* finalDetails=nullptr) noexcept {
        Finish(success?Outcome::Returned:Outcome::Failed,domain,raw,finalDetails);
    }
    ~Scope() noexcept {
        if(span.invocation) Finish(Adapter::countExceptions.load()()>exceptions?Outcome::Unwound:Outcome::NoResult);
    }
};
inline bool ReadSnapshot(Snapshot& snapshot) noexcept {
    Adapter::Call call{}; call.action=Adapter::Action::Snapshot; call.snapshot=&snapshot;
    Adapter::Invoke(call); return call.copied;
}
inline RecorderStatus Availability() noexcept { return Adapter::status.load(std::memory_order_acquire); }
inline const wchar_t* CapturePath() noexcept { return Adapter::path.load(std::memory_order_acquire); }
inline bool RetentionIncomplete() noexcept { return Adapter::retentionIncomplete.load(); }
inline void Stop() noexcept { Adapter::status.store(RecorderStatus::Stopped,std::memory_order_release); }
inline void Adapter::ReplayBinding() noexcept {
    if(bindingState.load(std::memory_order_acquire)!=2 || Availability()!=RecorderStatus::Ready || bindingEmitted.exchange(true)) return;
    Correlation c{}; c.valid=Correlation::Session; c.session=boundSession;
    Details d{}; d.valid=Details::Observed; d.observed=boundParent;
    Observe(SiteId::BridgeBinding,EventKind::BridgeBinding,c,d);
}
inline void BindBridge(uint64_t session,uint32_t parentPid) noexcept {
    if(!session || !parentPid) return;
    uint32_t empty=0;
    if(Adapter::bindingState.compare_exchange_strong(empty,1)){
        Adapter::boundSession=session; Adapter::boundParent=parentPid;
        Adapter::bindingState.store(2,std::memory_order_release);
    }
    Adapter::ReplayBinding();
}
void InitializeNative() noexcept; // Only the core startup translation unit calls this.
} // namespace Lemmylevni::Diagnostics::FaultEvidence
