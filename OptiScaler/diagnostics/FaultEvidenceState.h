#pragma once
#include <atomic>
#include <array>
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <limits>

namespace Lemmylevni::Diagnostics::FaultEvidence
{
enum class EvidenceClass : uint32_t { ApplicationWork, FileIo, CpuLock, CpuWait, GpuFence, QueueSubmission, ExternalSdk, Present, Ipc };
enum class Outcome : uint32_t { Running, Returned, Failed, Deferred, Cancelled, Unwound, NoResult };
enum class ResultDomain : uint32_t { None, HResult, Win32, Win32Wait, Ffx, XeFG, Ngx, ExceptionCode, Boolean, Vulkan, Lmxxf };
enum class EventKind : uint32_t { Request, Queued, Started, Prepared, Submitted, Completed, Cancelled, Failure, Input, BridgeBinding, LongReturn, Transition, Scope };
enum class SiteId : uint32_t {
#define FE_SITE(id, name, component, file, operation) name=id,
#include "FaultEvidenceSites.def"
#undef FE_SITE
};
struct Correlation {
    enum : uint32_t { Session=1,Generation=2,Frame=4,Render=8,Present=16,Viewport=32,RequestGeneration=64,
                     OwnerEpoch=128,SourceIdentity=256,SourceGeneration=512,Job=1024 };
    uint32_t valid{};
    uint64_t session{},generation{},frame{},render{},present{},viewport{},requestGeneration{},ownerEpoch{},sourceIdentity{},sourceGeneration{},job{};
};
struct Details {
    enum : uint32_t { Object=1,Expected=2,Observed=4,AuxiliaryError=8,Phase=16,Role=32,Detail=64 };
    uint32_t valid{};
    uint64_t object{},expected{},observed{},auxiliaryError{},phase{},role{},detail{};
};
struct Span { uint32_t slot{}, invocation{}; };
struct Record {
    uint32_t invocation{},parent{},thread{};
    SiteId site{}; EvidenceClass evidence{}; Outcome outcome{}; ResultDomain domain{}; EventKind kind{};
    uint64_t entered{},returned{},raw{};
    Correlation correlation{}; Details details{};
    enum : uint32_t { EndCopy=1, ReturnTimeMissing=2 };
    uint32_t flags{};
};
struct Header {
    uint32_t arch{},pid{};
    uint64_t birth{},capture{},frequency{},qpc{},utc{};
    char product[32]{}, build[96]{}, revision[44]{};
};
struct SlotView { bool committed{},incomplete{}; Record record{}; bool superseded{}; };
struct Snapshot {
    Header header{};
    uint32_t lossFlags{},dropped{},overwritten{};
    std::array<SlotView,64> live{};
    std::array<SlotView,256> history{};
    std::array<SlotView,16> failures{};
};

namespace Wire
{
using Word=std::atomic<uint32_t>;
static_assert(Word::is_always_lock_free && sizeof(Word)==4 && alignof(Word)==4);
constexpr uint32_t Magic=0x44564d4c, Format=1, Dictionary=1, Endian=0x01020304, MaxTicket=0x7fffffff;
constexpr unsigned HeaderWords=61, RecordWords=54;
enum Loss : uint32_t { LiveFull=1, HistoryBusy=2, FailureFull=4, FailureBusy=8, Sequence=16, Stale=32, Inconsistent=64, CounterApproximate=128 };
using Payload=std::array<uint32_t,RecordWords>;
using Metadata=std::array<uint32_t,HeaderWords>;
struct Slot {
    Word writer{},published{},salt{},publicationCheck{};
    std::array<Word,RecordWords> bank[2]{};
};
struct Mapping {
    Word ready{};
    std::array<Word,HeaderWords> header{};
    Word sequence{},lossFlags{},dropped{},overwritten{},failureGate{};
    Slot live[64]{};
    Word liveOwner[64]{};
    Slot history[256]{},failures[16]{};
    Word historySequence{},historyOrder[256]{};
};
static_assert(offsetof(Mapping,sequence)==248 && offsetof(Mapping,live)==268);
static_assert(sizeof(Slot)==448 && offsetof(Slot,publicationCheck)==12 && offsetof(Slot,bank)==16);
static_assert(offsetof(Slot,bank)+sizeof(Slot::bank[0])==232);
static_assert(offsetof(Mapping,liveOwner)==28940 && offsetof(Mapping,history)==29196 && offsetof(Mapping,failures)==143884);
static_assert(offsetof(Mapping,historySequence)==151052 && offsetof(Mapping,historyOrder)==151056);
static_assert(sizeof(Mapping)==152080 && sizeof(Mapping)<=1048576);

constexpr uint64_t Correlation::*CFields[]={&Correlation::session,&Correlation::generation,&Correlation::frame,&Correlation::render,
    &Correlation::present,&Correlation::viewport,&Correlation::requestGeneration,&Correlation::ownerEpoch,&Correlation::sourceIdentity,
    &Correlation::sourceGeneration,&Correlation::job};
constexpr uint64_t Details::*DFields[]={&Details::object,&Details::expected,&Details::observed,&Details::auxiliaryError,
    &Details::phase,&Details::role,&Details::detail};

inline void Put(uint32_t* p,uint64_t v) noexcept { p[0]=uint32_t(v); p[1]=uint32_t(v>>32); }
inline uint64_t Get(const uint32_t* p) noexcept { return p[0]|(uint64_t(p[1])<<32); }
inline uint32_t Hash(const uint32_t* p,size_t n,uint32_t salt=0) noexcept {
    uint32_t h=2166136261u^salt;
    for(size_t i=0;i<n;++i) h=(h^p[i])*16777619u;
    return h;
}
template<size_t N> inline void SetText(char (&dest)[N],const char* src) noexcept {
    size_t i=0;
    for(;i+1<N && src[i];++i) dest[i]=src[i];
    for(;i<N;++i) dest[i]=0;
}
inline Metadata EncodeHeader(const Header& h) noexcept {
    Metadata w{Magic,Format,Dictionary,sizeof(Mapping),Endian,h.arch,h.pid};
    Put(&w[7],h.birth); Put(&w[9],h.capture); Put(&w[11],h.frequency); Put(&w[13],h.qpc); Put(&w[15],h.utc);
    std::memcpy(&w[17],h.product,sizeof(h.product)); std::memcpy(&w[25],h.build,sizeof(h.build)); std::memcpy(&w[49],h.revision,sizeof(h.revision));
    w.back()=Hash(w.data(),60);
    return w;
}
inline Header DecodeHeader(const Metadata& w) noexcept {
    Header h{w[5],w[6],Get(&w[7]),Get(&w[9]),Get(&w[11]),Get(&w[13]),Get(&w[15])};
    std::memcpy(h.product,&w[17],sizeof(h.product)); std::memcpy(h.build,&w[25],sizeof(h.build)); std::memcpy(h.revision,&w[49],sizeof(h.revision));
    return h;
}
template<size_t N> inline bool ValidText(const char (&text)[N]) noexcept {
    size_t i=0;
    while(i<N && text[i]){
        if(uint8_t(text[i])<32 || uint8_t(text[i])>126) return false;
        ++i;
    }
    if(i==0 || i==N) return false;
    for(;i<N;++i) if(text[i]) return false;
    return true;
}
inline bool HexDigit(char c) noexcept {
    return (c>='0' && c<='9') || (c>='a' && c<='f');
}
inline bool ValidHeader(const Metadata& w) noexcept {
    if(w[0]!=Magic || w[1]!=Format || w[2]!=Dictionary || w[3]!=sizeof(Mapping) || w[4]!=Endian ||
       w.back()!=Hash(w.data(),60)) return false;
    const auto h=DecodeHeader(w);
    if((h.arch!=32 && h.arch!=64) || !h.pid || !h.birth || !h.capture || !h.frequency || !h.qpc || !h.utc ||
       !ValidText(h.product) || !ValidText(h.build) || !ValidText(h.revision) || std::strcmp(h.product,"Lemmylevni")) return false;
    if(!std::strcmp(h.revision,"unknown")) return true;
    if(std::strlen(h.revision)!=40) return false;
    for(unsigned i=0;i<40;++i) if(!HexDigit(h.revision[i])) return false;
    const size_t length=std::strlen(h.build);
    for(size_t i=0;i+14<=length;++i){
        if(h.build[i]!='(' || h.build[i+13]!=')') continue;
        unsigned j=0;
        while(j<12 && HexDigit(h.build[i+1+j])) ++j;
        if(j==12 && std::memcmp(h.build+i+1,h.revision,12)) return false;
    }
    return true;
}
inline bool ValidRecord(const uint32_t* w,uint32_t pub,unsigned pool) noexcept {
    if(!w[0] || w[0]!=(pub>>1) || !w[2] || !Get(w+8) || w[1]>=w[0] ||
       w[4]>uint32_t(EvidenceClass::Ipc) || w[5]>uint32_t(Outcome::NoResult) ||
       w[6]>uint32_t(ResultDomain::Lmxxf) || w[7]>uint32_t(EventKind::Scope) || w[14]>=2048 || w[37]>=128) return false;
    const auto outcome=Outcome(w[5]);
    const auto kind=EventKind(w[7]);
    if(outcome==Outcome::Running && (pool!=0 || Get(w+10) || w[6] || Get(w+12))) return false;
    const bool copied=(w[52]&Record::EndCopy)!=0;
    const bool missingTime=(w[52]&Record::ReturnTimeMissing)!=0;
    if(w[52]>3 || (copied && (pool!=1 || !w[1] || (kind!=EventKind::Failure && kind!=EventKind::LongReturn)))) return false;
    if(kind==EventKind::LongReturn && (!copied || missingTime)) return false;
    if(missingTime && (outcome==Outcome::Running || Get(w+10) || (kind!=EventKind::Scope && !copied))) return false;
    if(outcome!=Outcome::Running && !missingTime && Get(w+10)<Get(w+8)) return false;
    if((pool==0 && kind!=EventKind::Scope) || (pool==1 && kind==EventKind::Scope) ||
       (pool==2 && outcome!=Outcome::Failed) || (!w[6] && Get(w+12))) return false;
    for(unsigned i=0;i<11;++i) if(!(w[14]&(1u<<i)) && Get(w+15+2*i)) return false;
    for(unsigned i=0;i<7;++i) if(!(w[37]&(1u<<i)) && Get(w+38+2*i)) return false;
    switch(SiteId(w[3])){
#define FE_SITE(id,name,component,file,operation) case SiteId::name: return true;
#include "FaultEvidenceSites.def"
#undef FE_SITE
    default: return false;
    }
}
// On first Begin an empty slot can already have a reserved ticket, then a writer with that same ticket.
inline bool EmptyLiveOwnerMatches(uint32_t owner,uint32_t writer) noexcept {
    return owner<=MaxTicket && (!writer || writer==owner);
}
// A finished bank may temporarily coexist with the closing owner or with a later Begin reservation.
inline bool LiveOwnerMatches(uint32_t owner,uint32_t publication,Outcome outcome) noexcept {
    const auto id=publication>>1;
    if(outcome==Outcome::Running) return owner==id || owner==(id|0x80000000u);
    return owner==0 || owner==(id|0x80000000u) || (owner<=MaxTicket && owner!=id);
}
// Maintenance reads file bytes from an already-open handle, never treats arbitrary
// mapped bytes as constructed C++ atomics. Unknown slot integrity keeps the file.
inline bool ValidDiskSlots(const uint32_t* words,size_t count,uint32_t seed) noexcept {
    if(count!=sizeof(Mapping)/4) return false;
    for(unsigned i=0;i<336;++i){
        const unsigned pool=i<64?0:i<320?1:2;
        const size_t base=pool==0?offsetof(Mapping,live):pool==1?offsetof(Mapping,history):offsetof(Mapping,failures);
        const size_t index=pool==0?i:pool==1?i-64:i-320;
        const auto* slot=words+(base+index*sizeof(Slot))/4;
        const uint32_t pub=slot[1],salt=slot[2];
        if(pub!=slot[3] || salt!=(seed^(i+1))) return false;
        const uint32_t owner=pool==0?words[offsetof(Mapping,liveOwner)/4+index]:0;
        if(!pub){
            if(pool==0 && !EmptyLiveOwnerMatches(owner,slot[0])) return false;
            continue;
        }
        const uint32_t* bank=slot+4+(pub&1u)*RecordWords;
        if(bank[53]!=Hash(bank,53,salt) || !ValidRecord(bank,pub,pool)) return false;
        if(pool==0 && !LiveOwnerMatches(owner,pub,Outcome(bank[5]))) return false;
    }
    return true;
}
inline void Initialize(Mapping& m,const Header& h) noexcept {
    const auto w=EncodeHeader(h);
    for(unsigned i=0;i<w.size();++i) m.header[i].store(w[i],std::memory_order_relaxed);
    uint32_t i=0;
    auto salts=[&](auto& pool){ for(auto& slot:pool) slot.salt.store(w.back()^(++i),std::memory_order_relaxed); };
    salts(m.live); salts(m.history); salts(m.failures);
    m.ready.store(Magic,std::memory_order_release);
}
template<class T,size_t N> inline void EncodeFields(uint32_t* w,const T& obj,uint64_t T::*const (&fields)[N]) noexcept {
    *w++=obj.valid;
    for(unsigned i=0;i<N;++i,w+=2) Put(w,(obj.valid&(1u<<i)) ? obj.*fields[i] : 0);
}
template<class T,size_t N> inline void DecodeFields(const uint32_t* w,T& obj,uint64_t T::*const (&fields)[N]) noexcept {
    obj.valid=*w++;
    for(auto field:fields) { obj.*field=Get(w); w+=2; }
}
inline Payload Encode(const Record& r,uint32_t salt) noexcept {
    Payload w{r.invocation,r.parent,r.thread,uint32_t(r.site),uint32_t(r.evidence),uint32_t(r.outcome),uint32_t(r.domain),uint32_t(r.kind)};
    Put(&w[8],r.entered); Put(&w[10],r.returned); Put(&w[12],r.raw);
    EncodeFields(&w[14],r.correlation,CFields); EncodeFields(&w[37],r.details,DFields);
    w[52]=r.flags; w.back()=Hash(w.data(),53,salt);
    return w;
}
inline Record Decode(const Payload& w) noexcept {
    Record r{w[0],w[1],w[2],SiteId(w[3]),EvidenceClass(w[4]),Outcome(w[5]),ResultDomain(w[6]),EventKind(w[7]),
             Get(&w[8]),Get(&w[10]),Get(&w[12])};
    DecodeFields(&w[14],r.correlation,CFields); DecodeFields(&w[37],r.details,DFields); r.flags=w[52];
    return r;
}
inline bool Read(const Slot& slot,SlotView& out,int pool=-1,const Word* owner=nullptr) noexcept {
    out={};
    for(unsigned attempt=0;attempt<3;++attempt){
        auto pub=slot.published.load(std::memory_order_acquire);
        const uint32_t writer=slot.writer.load(std::memory_order_acquire);
        out.incomplete=writer!=0;
        if(pub!=slot.publicationCheck.load(std::memory_order_acquire)) continue;
        if(!pub){
            if(owner){
                const uint32_t reservation=owner->load(std::memory_order_acquire);
                if(!EmptyLiveOwnerMatches(reservation,writer)) continue;
                if(reservation) out.incomplete=true;
            }
            return !out.incomplete;
        }
        Payload w{};
        const auto& bank=slot.bank[pub&1u];
        for(unsigned i=0;i<w.size();++i) w[i]=bank[i].load(std::memory_order_acquire);
        if(pub!=slot.published.load(std::memory_order_acquire) || pub!=slot.publicationCheck.load(std::memory_order_acquire)) continue;
        if(w[0]!=(pub>>1) || !w[0] || w.back()!=Hash(w.data(),53,slot.salt.load(std::memory_order_relaxed))) break;
        if(pool>=0 && !ValidRecord(w.data(),pub,unsigned(pool))) break;
        if(owner){
            const uint32_t reservation=owner->load(std::memory_order_acquire);
            const auto outcome=Outcome(w[5]);
            if(!LiveOwnerMatches(reservation,pub,outcome)) continue;
            if(outcome==Outcome::Running && (reservation&0x80000000u)) out.incomplete=true;
        }
        out.record=Decode(w); out.committed=true; return true;
    }
    out.incomplete=true; return false;
}
inline bool Claim(Slot& s,uint32_t ticket) noexcept {
    uint32_t empty=0;
    return s.writer.compare_exchange_strong(empty,ticket,std::memory_order_acq_rel);
}
// Caller owns writer from Claim through Release. The old committed bank stays readable.
struct ContinuePublication { void operator()() const noexcept {} };
template<class AfterFirstWord=ContinuePublication>
inline void Publish(Slot& s,const Record& r,AfterFirstWord afterFirstWord={}) noexcept {
    const uint32_t index=1u-(s.published.load(std::memory_order_relaxed)&1u);
    auto data=Encode(r,s.salt.load(std::memory_order_relaxed));
    s.bank[index][0].store(data[0],std::memory_order_release);
    afterFirstWord(); // Empty at production instantiations. The child fixture can die at this exact store boundary.
    for(unsigned i=1;i<data.size();++i) s.bank[index][i].store(data[i],std::memory_order_release);
    const uint32_t tag=(r.invocation<<1)|index;
    s.publicationCheck.store(tag,std::memory_order_release);
    s.published.store(tag,std::memory_order_release);
}
inline void Release(Slot& s) noexcept { s.writer.store(0,std::memory_order_release); }
inline void Count(Mapping& m,Word& word) noexcept {
    auto value=word.load(std::memory_order_relaxed);
    for(unsigned i=0;i<3 && value!=UINT32_MAX;++i)
        if(word.compare_exchange_strong(value,value+1,std::memory_order_relaxed)) return;
    m.lossFlags.fetch_or(CounterApproximate,std::memory_order_relaxed);
}
inline void Drop(Mapping& m,Loss reason) noexcept {
    m.lossFlags.fetch_or(reason,std::memory_order_relaxed); Count(m,m.dropped);
}
inline uint32_t Next(Mapping& m,Word& counter) noexcept {
    auto value=counter.load(std::memory_order_relaxed);
    for(unsigned i=0;i<8 && value<MaxTicket;++i)
        if(counter.compare_exchange_strong(value,value+1,std::memory_order_relaxed)) return value+1;
    Drop(m,Sequence); return 0;
}
inline uint32_t Ticket(Mapping& m) noexcept { return Next(m,m.sequence); }
inline bool SameCorrelation(const Correlation& x,const Correlation& y) noexcept {
    if(x.valid!=y.valid) return false;
    for(unsigned i=0;i<std::size(CFields);++i)
        if((x.valid&(1u<<i)) && x.*CFields[i]!=y.*CFields[i]) return false;
    return true;
}
inline bool SameKey(const Record& a,const Record& b) noexcept {
    return SameCorrelation(a.correlation,b.correlation) && (a.correlation.valid || a.invocation==b.invocation);
}
inline void RetainFailure(Mapping& m,const Record& r) noexcept {
    uint32_t empty=0;
    if(!m.failureGate.compare_exchange_strong(empty,r.invocation)){ Drop(m,FailureBusy); return; }
    // Immutable first retained record per exact known key. No waiting behind another error.
    bool retained=false;
    for(auto& s:m.failures){
        SlotView prior{}; Read(s,prior);
        if(prior.incomplete){ Drop(m,Inconsistent); retained=true; break; }
        if(prior.committed){
            if(SameKey(prior.record,r)){retained=true; break;}
            continue;
        }
        if(Claim(s,r.invocation)){ Publish(s,r); Release(s); retained=true; }
        break;
    }
    if(!retained) Drop(m,FailureFull);
    m.failureGate.store(0,std::memory_order_release);
}
inline void History(Mapping& m,const Record& r,uint32_t ticket) noexcept {
    // ticket is the sparse publication's own order (a long operation may have an old invocation).
    const auto order=Next(m,m.historySequence); if(!order) return;
    const auto index=(order-1)%256;
    auto& s=m.history[index];
    if(!Claim(s,ticket)){ Drop(m,HistoryBusy); return; }
    // History stores its unique event ticket; the scope invocation becomes its parent.
    Record event=r;
    if(ticket!=r.invocation){ event.parent=r.invocation; event.invocation=ticket; event.flags|=Record::EndCopy; }
    auto prior=s.published.load(std::memory_order_relaxed)>>1;
    if(prior>=ticket || m.historyOrder[index].load(std::memory_order_relaxed)>=order) Drop(m,HistoryBusy);
    else { if(prior) Count(m,m.overwritten); m.historyOrder[index].store(order,std::memory_order_relaxed); Publish(s,event); }
    Release(s);
}
inline Span Start(Mapping& m,SiteId site,EvidenceClass cls,const Correlation& c,const Details& d,uint32_t thread,uint64_t now,uint32_t parent) noexcept {
    const auto id=Ticket(m); if(!id) return {};
    for(uint32_t i=0;i<64;++i){
        const auto index=(id-1+i)%64;
        auto& s=m.live[index];
        uint32_t empty=0;
        if(!m.liveOwner[index].compare_exchange_strong(empty,id,std::memory_order_acq_rel)) continue;
        if(!Claim(s,id)){m.liveOwner[index].store(0);continue;}
        auto prior=s.published.load(std::memory_order_acquire);
        // A running scope owns its slot. A delayed reservation cannot displace a newer ticket.
        if(prior && ((prior>>1)>=id || s.bank[prior&1][5].load(std::memory_order_relaxed)==uint32_t(Outcome::Running))){
            Release(s); m.liveOwner[index].store(0); continue;
        }
        Record r{id,parent,thread,site,cls,Outcome::Running,ResultDomain::None,EventKind::Scope,now,0,0,c,d};
        Publish(s,r); Release(s); return {index,id};
    }
    Drop(m,LiveFull); return {};
}
template<class AfterFirstWord=ContinuePublication>
inline void Finish(Mapping& m,Span span,Outcome outcome,ResultDomain domain,uint64_t raw,const Details* finalDetails,
                   uint64_t now,AfterFirstWord afterFirstWord={}) noexcept {
    if(!span.invocation || span.invocation>MaxTicket || span.slot>=64 || outcome==Outcome::Running) return;
    auto& s=m.live[span.slot];
    auto owner=span.invocation;
    if(!m.liveOwner[span.slot].compare_exchange_strong(owner,owner|0x80000000u)){Drop(m,Stale);return;}
    if(!Claim(s,span.invocation)){Drop(m,Inconsistent);return;}
    SlotView v{}; Read(s,v);
    if(!v.committed || v.record.invocation!=span.invocation || v.record.outcome!=Outcome::Running){
        Release(s); Drop(m,Stale); return;
    }
    auto& r=v.record; r.outcome=outcome; r.domain=domain; r.raw=raw; r.returned=now;
    if(!now || now<r.entered){ r.returned=0; r.flags|=Record::ReturnTimeMissing; Drop(m,Inconsistent); }
    if(finalDetails){
        for(unsigned i=0;i<std::size(DFields);++i) if(finalDetails->valid&(1u<<i)) r.details.*DFields[i]=(*finalDetails).*DFields[i];
        r.details.valid|=finalDetails->valid;
    }
    Publish(s,r,afterFirstWord); Release(s); m.liveOwner[span.slot].store(0,std::memory_order_release);
    if(outcome==Outcome::Failed) RetainFailure(m,r);
    const uint64_t frequency=m.header[11].load(std::memory_order_relaxed) | (uint64_t(m.header[12].load(std::memory_order_relaxed))<<32);
    if(outcome==Outcome::Failed || (now>=r.entered && now-r.entered>=frequency/20+(frequency%20!=0))){
        r.kind=outcome==Outcome::Failed?EventKind::Failure:EventKind::LongReturn;
        if(auto ticket=Ticket(m)) History(m,r,ticket);
    }
}
inline void Event(Mapping& m,SiteId site,EventKind kind,const Correlation& c,const Details& d,Outcome outcome,ResultDomain domain,uint64_t raw,
                  uint32_t thread,uint64_t now,uint32_t parent) noexcept {
    const auto id=Ticket(m); if(!id) return;
    Record r{id,parent,thread,site,kind==EventKind::BridgeBinding?EvidenceClass::Ipc:EvidenceClass::ApplicationWork,outcome,domain,kind,now,now,raw,c,d};
    if(outcome==Outcome::Failed) RetainFailure(m,r);
    History(m,r,id);
}
inline bool SnapshotInto(const Mapping& m,Snapshot& s) noexcept {
    if(m.ready.load(std::memory_order_acquire)!=Magic) return false;
    Metadata h{}; for(unsigned i=0;i<h.size();++i) h[i]=m.header[i].load();
    if(!ValidHeader(h)) return false;
    s.header=DecodeHeader(h);
    unsigned ordinal=0;
    auto copy=[&](const auto& src,auto& dst,int pool){
        for(unsigned i=0;i<dst.size();++i){
            if(src[i].salt.load(std::memory_order_acquire)!=(h.back()^(++ordinal))){
                dst[i]={}; dst[i].incomplete=true;
            } else Read(src[i],dst[i],pool,pool==0?&m.liveOwner[i]:nullptr);
        }
    };
    copy(m.live,s.live,0); copy(m.history,s.history,1); copy(m.failures,s.failures,2);
    // Sequential slot reads can straddle End. A copied return explicitly names its scope.
    for(auto& v:s.live){
        if(!v.committed || v.record.outcome!=Outcome::Running) continue;
        const auto matches=[&](const SlotView& e){
            if(!e.committed) return false;
            const auto& r=e.record;
            const auto scope=(r.flags&Record::EndCopy)?r.parent:r.kind==EventKind::Scope?r.invocation:0;
            return scope==v.record.invocation && r.thread==v.record.thread && r.site==v.record.site &&
                r.entered==v.record.entered && r.evidence==v.record.evidence && SameCorrelation(r.correlation,v.record.correlation);
        };
        for(const auto& e:s.history) if(matches(e)){v.superseded=true;break;}
        if(!v.superseded) for(const auto& e:s.failures) if(matches(e)){v.superseded=true;break;}
        if(v.superseded){v.incomplete=true;v.committed=false;}
    }
    s.lossFlags=m.lossFlags.load(); s.dropped=m.dropped.load(); s.overwritten=m.overwritten.load();
    return true;
}
} // namespace Wire
} // namespace Lemmylevni::Diagnostics::FaultEvidence
