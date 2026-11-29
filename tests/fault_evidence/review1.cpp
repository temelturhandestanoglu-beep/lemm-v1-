#include "OptiScaler/diagnostics/FaultEvidence.h"
#include "OptiScaler/diagnostics/FaultEvidenceRetention.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <thread>
#include <string>
#include <vector>
#if defined(LMVD_REVIEW2_PROBE)
#include <csignal>
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>
#endif
using namespace Lemmylevni::Diagnostics::FaultEvidence;
using namespace Lemmylevni::Diagnostics::FaultEvidence::Wire;
Mapping m;
auto mainThread = std::this_thread::get_id();
void dispatch(Adapter::Call& c) noexcept {
    Adapter::RecordCall(m,c,std::this_thread::get_id()==mainThread?1u:2u,100);
}
void file(const char* name, const void* data) {
    std::ofstream stream(name,std::ios::binary);
    stream.write(static_cast<const char*>(data),sizeof(m));
}
#if defined(LMVD_REVIEW2_PROBE)
// The Python driver adds just this call between the two actual Finish CAS operations in a private header copy.
namespace Lemmylevni::Diagnostics::FaultEvidence::Wire {
void TestAfterClosingOwner(Mapping& mapped,Span span) noexcept {
    if(&mapped==&::m)return; // ordinary control/long-return fixture
    Snapshot snapshot{};
    assert(SnapshotInto(mapped,snapshot));
    const auto& slot=snapshot.live[span.slot];
    std::printf("closing owner=%u writer=%u committed=%u incomplete=%u outcome=%u\n",
                mapped.liveOwner[span.slot].load(),mapped.live[span.slot].writer.load(),
                slot.committed,slot.incomplete,unsigned(slot.record.outcome));
    std::fflush(stdout);
    std::raise(SIGKILL);
}
}
#endif
int main(int argc,char** argv) {
    Header h{64,42,612,14,1000,100,123};
    SetText(h.product,"Lemmylevni");SetText(h.build,"review");SetText(h.revision,"unknown");Initialize(m,h);
    constexpr auto site=SiteId::BridgeBinding;constexpr auto cls=EvidenceClass::ApplicationWork;
    std::string mode=argv[1];
#if defined(LMVD_REVIEW2_PROBE)
    if(mode=="closing"){
        int fd=open(argv[2],O_RDWR|O_CREAT|O_EXCL,0600);assert(fd>=0 && ftruncate(fd,sizeof(Mapping))==0);
        void* base=mmap(nullptr,sizeof(Mapping),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);assert(base!=MAP_FAILED);
        auto& mapped=*new(base) Mapping{};
        Initialize(mapped,h);
        auto span=Start(mapped,site,cls,{},{},1,100,0);assert(span.invocation==1);
        Finish(mapped,span,Outcome::Returned,ResultDomain::Boolean,1,nullptr,101);
        return 8;
    }
#endif
    if(mode=="empty-owner"){
        auto valid=[&]{
            std::vector<uint32_t> image(sizeof(m)/4);
            std::memcpy(image.data(),&m,sizeof(m));
            return ValidDiskSlots(image.data(),image.size(),m.header.back().load());
        };
        m.liveOwner[0].store(1);bool reserved=valid();
        m.liveOwner[0].store(0x80000000u);bool impossible=valid();file(argv[2],&m);
        std::printf("empty reserved=%u impossible=%u\n",reserved,impossible);
        return 0;
    }
    if(mode=="retain"){
        struct Candidate {unsigned birth{},capture{};};
        unsigned pos=0,deleted=0;
        std::vector<unsigned> kept;
        auto inspect=[&](Candidate& c){
            c={1,pos};
            if(pos==33)return Maintenance::Eligibility::Keep;
            if(pos==37)return Maintenance::Eligibility::Unknown;
            return Maintenance::Eligibility::Terminated;
        };
        auto next=[&]{return ++pos==260?Maintenance::Advance::End:Maintenance::Advance::More;};
        auto remove=[&](Candidate c){
            assert(c.capture<240 && c.capture!=33 && c.capture!=37);
            if(c.capture==16)return false; // changed on final revalidation
            ++deleted;return true;
        };
        const auto complete=Maintenance::RetainRecent<Candidate>(inspect,next,remove);
        assert(!complete && pos==256 && deleted==237);
        std::puts("bounded retention progress");
        return 0;
    }
    if(mode=="end-clock-stress"){
        for(unsigned i=0;i<128;++i){
            auto a=Start(m,site,cls,{},{},1,100,0);assert(a.invocation);
            Adapter::Call c{};c.action=Adapter::Action::End;c.span=a;c.outcome=Outcome::Failed;c.domain=ResultDomain::Win32;c.raw=5;
            Adapter::RecordCall(m,c,0,i%2?101:0);
            SlotView v{};Read(m.live[a.slot],v,0);
            assert(v.committed && v.record.raw==5 && v.record.outcome==Outcome::Failed &&
                   ((v.record.flags&Record::ReturnTimeMissing)!=0)==(i%2==0) && m.liveOwner[a.slot].load()==0);
        }
        std::puts("native result retained with incomplete clock/thread samples");
        return 0;
    }
    if(mode=="history") {
        Record old{Ticket(m),0,1,site,cls,Outcome::Returned,ResultDomain::None,EventKind::Completed,100,100,0,{},{}};
        for(unsigned i=0;i<256;++i) Event(m,site,EventKind::Completed,{},{},Outcome::Returned,ResultDomain::None,0,2,200+i,0);
        SlotView before{},after{};Read(m.history[0],before,1);History(m,old,old.invocation);Read(m.history[0],after,1);
        std::printf("history selected slot: ticket %u QPC %llu -> ticket %u QPC %llu; loss flags %u\n",before.record.invocation,(unsigned long long)before.record.entered,after.record.invocation,(unsigned long long)after.record.entered,m.lossFlags.load());
    } else if(mode=="ancestry") {
        Adapter::Arm();Adapter::Ready(dispatch);
        Span a[64];for(auto& s:a) s=Begin(site,cls);
        std::thread closer([&]{for(unsigned i=0;i<63;++i) End(a[i],Outcome::Returned);});closer.join();
        auto child=Begin(site,cls);auto grandchild=Begin(site,cls);SlotView observed{};Read(m.live[grandchild.slot],observed,0);
        std::printf("expected parent %u; recorded parent %u; TLS depth %u; loss flags %u\n",child.invocation,observed.record.parent,Adapter::parents.count,m.lossFlags.load());
    } else if(mode=="mixed") {
        auto a=Start(m,site,cls,{},{},1,100,0);
        std::vector<char> bytes(sizeof(m));auto boundary=offsetof(Mapping,history);
        std::memcpy(bytes.data(),&m,boundary);
        Finish(m,a,Outcome::Failed,ResultDomain::Win32,5,nullptr,150);
        std::memcpy(bytes.data()+boundary,reinterpret_cast<char*>(&m)+boundary,sizeof(m)-boundary);
        file(argv[2],bytes.data());
        // A raw acquisition can cover live slots before End and history/failures afterwards.
        // Use the identical quiescent image for the in-process Snapshot reader.
        static_assert(std::is_trivially_copyable_v<Mapping>);
        std::memcpy(static_cast<void*>(&m),bytes.data(),bytes.size());
        Snapshot snap{};assert(SnapshotInto(m,snap));
        assert(snap.live[a.slot].superseded==(mode!="child"));
        assert(snap.live[a.slot].committed==(mode=="child"));
    } else if(mode=="long" || mode=="child") {
        auto a=Start(m,site,cls,{},{},1,100,0);
        std::vector<char> bytes(sizeof(m));const auto boundary=offsetof(Mapping,history);
        std::memcpy(bytes.data(),&m,boundary);
        if(mode=="long") {
            Finish(m,a,Outcome::Returned,ResultDomain::Boolean,1,nullptr,500);
        } else {
            Event(m,site,EventKind::Failure,{},{},Outcome::Failed,ResultDomain::Win32,5,1,100,a.invocation);
        }
        std::memcpy(bytes.data()+boundary,reinterpret_cast<char*>(&m)+boundary,sizeof(m)-boundary);
        file(argv[2],bytes.data());
        // A raw acquisition can cover live slots before End and history/failures afterwards.
        // Use the identical quiescent image for the in-process Snapshot reader.
        static_assert(std::is_trivially_copyable_v<Mapping>);
        std::memcpy(static_cast<void*>(&m),bytes.data(),bytes.size());
        Snapshot snap{};assert(SnapshotInto(m,snap));
        assert(snap.live[a.slot].superseded==(mode!="child"));
        assert(snap.live[a.slot].committed==(mode=="child"));
    } else if(mode=="clock") {
        auto a=Start(m,site,cls,{},{},1,100,0);
        Adapter::Call c{};c.action=Adapter::Action::End;c.span=a;c.outcome=Outcome::Returned;Adapter::RecordCall(m,c,1,0);
        SlotView v{};Read(m.live[a.slot],v,0);
        file(argv[2],&m);
        std::printf("after End: owner %u; outcome %u; loss flags %u\n",m.liveOwner[a.slot].load(),unsigned(v.record.outcome),m.lossFlags.load());
    } else if(mode=="publication") {
        auto a=Start(m,site,cls,{},{},1,100,0);Finish(m,a,Outcome::Returned,ResultDomain::Boolean,1,nullptr,101);
        auto clean=m.live[0].published.load();
        for(unsigned bit=1;bit<=2;++bit) {
            m.live[0].published.store(clean^bit);Snapshot s{};SnapshotInto(m,s);
            std::vector<uint32_t> b(sizeof(m)/4);std::memcpy(b.data(),&m,sizeof(m));
            std::printf("publication %u->%u; native committed/incomplete/outcome %u/%u/%u; maintenance valid %u\n",clean,clean^bit,s.live[0].committed,s.live[0].incomplete,unsigned(s.live[0].record.outcome),ValidDiskSlots(b.data(),b.size(),m.header.back().load()));
            file(argv[bit+1],&m);
        }
    }
}
