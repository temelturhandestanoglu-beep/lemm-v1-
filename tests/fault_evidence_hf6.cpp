#include "OptiScaler/diagnostics/FaultEvidence.h"
#include <cassert>
#include <thread>
#include <memory>
#include <vector>
#include <string>
using namespace Lemmylevni::Diagnostics::FaultEvidence;
using namespace Lemmylevni::Diagnostics::FaultEvidence::Wire;
constexpr auto site = SiteId::BridgeBinding;
constexpr auto cls = EvidenceClass::ApplicationWork;
struct Fixture {
    std::unique_ptr<Mapping> storage{new Mapping{}};
    Fixture() { Header h{}; h.pid=42; h.birth=45; h.capture=73; h.frequency=1000; h.qpc=100; h.utc=20;
        h.arch=64; SetText(h.product,"Lemmylevni"); SetText(h.build,"test"); SetText(h.revision,"unknown"); Initialize(*storage,h); }
};
void open_span_survives_other_thread_history_wrap() {
    Fixture f; auto& m=*f.storage;
    const auto a=Start(m,site,cls,{}, {},1,100,0);
    std::thread b([&] { for(unsigned i=0;i<2000;++i) Event(m,site,EventKind::Completed,{}, {},Outcome::Returned,ResultDomain::None,0,2,i+100,0); });
    b.join(); SlotView s{}; Read(m.live[a.slot],s);
    assert(s.committed && s.record.invocation==a.invocation && s.record.outcome==Outcome::Running);
    assert(m.overwritten.load()>0);
}
void old_token_cannot_end_new_operation() {
    Fixture f; auto& m=*f.storage;
    auto a=Start(m,site,cls,{}, {},1,100,0); Finish(m,a,Outcome::Returned,ResultDomain::None,0,nullptr,105);
    Span b{};
    for(unsigned i=0;i<64;++i) { b=Start(m,site,cls,{}, {},1,101,0); if(b.slot==a.slot) break; }
    assert(a.slot==b.slot && a.invocation!=b.invocation);
    Finish(m,a,Outcome::Failed,ResultDomain::HResult,10,nullptr,110);
    SlotView s{}; Read(m.live[b.slot],s); assert(s.committed && s.record.invocation==b.invocation && s.record.outcome==Outcome::Running);
}
void first_error_not_relabelled_by_deferred() {
    Fixture f; auto& m=*f.storage;
    Correlation c{}; c.valid=Correlation::RequestGeneration; c.requestGeneration=9;
    Event(m,site,EventKind::Failure,c,{},Outcome::Failed,ResultDomain::Win32,5,2,100,0);
    Event(m,site,EventKind::Transition,c,{},Outcome::Deferred,ResultDomain::Boolean,0,2,200,0);
    Event(m,site,EventKind::Failure,c,{},Outcome::Failed,ResultDomain::HResult,200,2,300,0);
    unsigned n=0; for(auto& s:m.failures){SlotView v{}; Read(s,v); if(v.committed){ ++n; assert(v.record.raw==5 && v.record.domain==ResultDomain::Win32); }}
    assert(n==1);
    Correlation additional=c;additional.valid|=Correlation::SourceGeneration; additional.sourceGeneration=0;
    Event(m,site,EventKind::Failure,additional,{},Outcome::Failed,ResultDomain::Boolean,0,2,301,0);
    for(unsigned i=0;i<2;++i) Event(m,site,EventKind::Failure,{}, {},Outcome::Failed,ResultDomain::Boolean,0,2,302+i,0);
    n=0;for(auto& s:m.failures){SlotView v{};Read(s,v);if(v.committed)++n;}assert(n==4);
}
void capacity_and_ticket_limit(){
    Fixture f; auto& m=*f.storage;
    for(unsigned i=0;i<64;++i)assert(Start(m,site,cls,{}, {},1,100,0).invocation);
    assert(!Start(m,site,cls,{}, {},1,100,0).invocation && (m.lossFlags.load()&LiveFull));
    for(unsigned i=0;i<20;++i){
        Correlation c{}; c.valid=Correlation::Job; c.job=i;
        Event(m,site,EventKind::Failure,c,{},Outcome::Failed,ResultDomain::Boolean,0,1,100,0);
    }
    assert(m.lossFlags.load()&FailureFull);
    m.sequence.store(MaxTicket-1);
    auto ticket=Ticket(m); assert(ticket==MaxTicket); assert(Ticket(m)==0 && Ticket(m)==0 && (m.lossFlags.load()&Sequence));
}
void concurrent_complete_records(){
    Fixture f; auto& m=*f.storage;
    std::atomic<unsigned> active{6};
    std::vector<std::thread> workers;
    for(unsigned t=1;t<=6;++t)workers.emplace_back([&,t]{
        for(unsigned i=1;i<1500;++i){
            Details d{};d.valid=Details::Expected|Details::Observed;d.expected=(uint64_t(t)<<32)|i;d.observed=~d.expected;
            Correlation c{};c.valid=Correlation::Job;c.job=d.expected;
            Event(m,site,EventKind::Completed,c,d,Outcome::Returned,ResultDomain::None,0,t,100+i,0);
            auto a=Start(m,site,cls,c,d,t,101+i,0); Finish(m,a,Outcome::Returned,ResultDomain::Boolean,1,nullptr,102+i);
        }
        --active;
    });
    do {
        for(auto& s:m.history){
            SlotView v; Read(s,v); if(!v.committed)continue;
            assert(v.record.details.observed==~v.record.details.expected);
            assert(v.record.correlation.job==v.record.details.expected);
        }
    } while(active.load());
    for(auto& t:workers)t.join();
    for(auto& s:m.live){SlotView v{};Read(s,v);assert(!v.committed || v.record.outcome!=Outcome::Running);}
    assert(m.overwritten.load()>0);
    // Force the destination contested. A delayed older reservation cannot overwrite a later reuse.
    auto& busy=m.history[m.historySequence.load()%256];
    assert(Claim(busy,20)); auto before=busy.published.load();
    Event(m,site,EventKind::Started,{},{},Outcome::Returned,ResultDomain::None,0,1,100,0);
    assert(busy.published.load()==before && (m.lossFlags.load()&HistoryBusy));Release(busy);
    auto index=m.historySequence.load()%256;
    m.historyOrder[index].store(MaxTicket);
    before=m.history[index].published.load();
    Event(m,site,EventKind::Started,{},{},Outcome::Returned,ResultDomain::None,0,1,100,0);
    assert(m.history[index].published.load()==before);
}
static Mapping* installed{};
static std::atomic<uint64_t> clockNow{1000};
static std::atomic<bool> pauseDispatch{},inDispatch{};
void dispatch(Adapter::Call& c) noexcept {
    if(pauseDispatch.load()){
        inDispatch=true;
        while(pauseDispatch.load())std::this_thread::yield();
    }
    Adapter::RecordCall(*installed,c,1,++clockNow);
}
void facade(const std::string& mode){
    assert(!Begin(site,cls).invocation && Availability()==RecorderStatus::Uninitialized);
    BindBridge(123,42);
    if(mode=="early-stop"){
        Stop();assert(!Adapter::Arm() && Availability()==RecorderStatus::Stopped);return;
    }
    Fixture f; installed=f.storage.get(); assert(Adapter::Arm());
    if(mode=="stop-init"){
        Stop();Adapter::Ready(dispatch);assert(Availability()==RecorderStatus::Stopped && !Begin(site,cls).invocation);return;
    }
    unsigned tries=0;
    assert(!Adapter::TryDirectories([&]{++tries;return false;},[&]{++tries;return false;}) && tries==2);
    assert(Adapter::TryDirectories([&]{++tries;return false;},[&]{++tries;return true;}) && tries==4);
    Adapter::Ready(dispatch);BindBridge(123,42);
    if(mode=="stop-active"){
        pauseDispatch=true;
        std::thread t([]{auto a=Begin(site,cls);assert(a.invocation);});
        while(!inDispatch.load())std::this_thread::yield();
        Stop();assert(!Begin(site,cls).invocation);pauseDispatch=false;t.join();
        SlotView v{};Read(installed->live[1],v);assert(v.committed && v.record.outcome==Outcome::Running);
        return;
    }
    Details first{};first.valid=Details::Expected;first.expected=42;
    {
        Scope outer(site,cls,{},first);
        try { Scope nested(site,cls); throw 3; } catch(int x){assert(x==3);}
        {Scope normal(site,cls);}
        Details end{};end.valid=Details::Observed|Details::AuxiliaryError;end.observed=77;end.auxiliaryError=5;
        outer.Finish(Outcome::Failed,ResultDomain::Win32Wait,0xffffffff,&end);
        outer.Returned(ResultDomain::Boolean,1,true);
    }
    auto snap=std::make_unique<Snapshot>();assert(ReadSnapshot(*snap));
    unsigned binds=0;for(auto& v:snap->history)if(v.committed&&v.record.kind==EventKind::BridgeBinding){
        assert(v.record.correlation.session==123 && v.record.details.observed==42); ++binds;
    }
    assert(binds==1);
    uint32_t parent=0,one=0,two=0;
    for(auto& v:snap->live)if(v.committed){
        const auto& r=v.record;
        if(r.outcome==Outcome::Failed){
            parent=r.invocation;
            assert(r.domain==ResultDomain::Win32Wait && r.raw==0xffffffff && r.details.auxiliaryError==5);
            assert(r.details.expected==42 && r.details.observed==77);
        }
        if(r.outcome==Outcome::Unwound)one=r.parent;
        if(r.outcome==Outcome::NoResult)two=r.parent;
    }
    assert(parent && one==parent && two==parent);
    auto transferred=Begin(site,cls);std::thread t([&]{End(transferred,Outcome::Returned);});t.join();
    auto independent=Begin(site,cls);SlotView v{};Read(installed->live[independent.slot],v);assert(v.record.parent==0);
    End(independent,Outcome::Returned);
    assert(Adapter::InPageAddress(0xc0000006,3,0x1000,0x1000));
    assert(!Adapter::InPageAddress(0xc0000005,3,0x1000,0x1000) && !Adapter::InPageAddress(0xc0000006,2,0x1000,0x1000));
    assert(!Adapter::InPageAddress(0xc0000006,3,0xfff,0x1000));
    assert(!Adapter::InPageAddress(0xc0000006,3,0x1000+sizeof(Mapping),0x1000));
    Stop();
}

void corrupt_slot_cannot_supply_snapshot_or_retention(){
    Fixture f; auto& m=*f.storage;
    auto s=Start(m,site,cls,{}, {},1,101,0);
    auto bytes=std::make_unique<uint32_t[]>(sizeof(m)/4);
    std::memcpy(bytes.get(),&m,sizeof(m));
    const auto seed=m.header.back().load();
    assert(ValidDiskSlots(bytes.get(),sizeof(m)/4,seed) && !ValidDiskSlots(bytes.get(),sizeof(m)/4-1,seed));
    bytes[offsetof(Mapping,live)/4+2]^=1;assert(!ValidDiskSlots(bytes.get(),sizeof(m)/4,seed));
    auto& slot=m.live[s.slot];auto b=slot.published.load()&1;
    slot.bank[b][3].store(0xffffffff);
    auto snap=std::make_unique<Snapshot>();assert(SnapshotInto(m,*snap));
    assert(!snap->live[s.slot].committed && snap->live[s.slot].incomplete);
}

int main(int argc,char** argv){
    if(argc==2){facade(argv[1]);return 0;}
    open_span_survives_other_thread_history_wrap();old_token_cannot_end_new_operation();first_error_not_relabelled_by_deferred();
    capacity_and_ticket_limit();concurrent_complete_records();corrupt_slot_cannot_supply_snapshot_or_retention(); return 0;
}
