#include "../OptiScaler/diagnostics/NrFrameDiagnostics.h"
#include "../OptiScaler/diagnostics/TrySnapshot.h"
#include "../OptiScaler/dlssnr/amd/RetainedQueue.h"
#include <cassert>
#include <thread>
#include <vector>
#include <iostream>
#include <filesystem>
#include <future>
#include <chrono>
struct Queue {
    int refs=1; bool alive=true;
    void AddRef(){assert(alive);++refs;}
    void Release(){assert(alive);if(!--refs)alive=false;}
    void Use(){assert(alive);}
};
int main(int argc,char** argv){
    assert(argc==2);
    using namespace Lemmylevni::NrDiagnostics;
    // A queue rotation must not invalidate the queue borrowed for the current Run.
    Queue a,b;
    AmdPreSr::RetainedQueue<Queue> queues;
    queues.Set(&a);a.Release();
    {
        auto borrow=queues.Borrow();assert(borrow.Get()==&a);
        queues.Set(&b);b.Release();assert(a.alive);
        borrow.Get()->Use(); // models the final ReadGpuTime, after rotation.
        queues.Clear();assert(!b.alive);assert(a.alive);
    }
    assert(!a.alive);
    assert(!queues.Borrow().Get());
    // A self-assignment and moving a lease cannot double-release its queue.
    Queue c;queues.Set(&c);queues.Set(&c);assert(c.refs==2);
    {auto first=queues.Borrow();auto moved=std::move(first);assert(!first.Get());moved.Get()->Use();}
    assert(c.refs==2);queues.Clear();c.Release();assert(!c.alive);
    // The same input id crosses prepare and submission; unavailable age stays unknown.
    Event e;e.frame=42;e.phase=Phase::Record;e.reason=Reason::QueueUnavailable;
    auto unknown=Format(e);assert(unknown.find("frame=42")!=std::string::npos);
    assert(unknown.find("result_age_ms=unknown")!=std::string::npos);
    assert(unknown.find("depth=unknown")!=std::string::npos);
    e.phase=Phase::Submit;e.reason=Reason::Admitted;e.depth=Guide::ExtentValid;e.motion=Guide::Missing;
    e.reset=Reset::Source;e.ageMs=0;
    auto admitted=Format(e);assert(admitted.find("frame=42 phase=submit")!=std::string::npos);
    assert(admitted.find("result_age_ms=0")!=std::string::npos);
    assert(admitted.find("motion=missing")!=std::string::npos);
    assert(!ObservationAge(100,101));assert(!ObservationAge(100,0));
    assert(ObservationAge(120,100)==20);
    e.ageMs.reset();e.observationAgeMs=20;
    auto observed=Format(e);
    assert(observed.find("result_age_ms=unknown")!=std::string::npos);
    assert(observed.find("cpu_observation_age_ms=20")!=std::string::npos);
    assert(ExtentValidity(false,0,0,1920,1080)==Guide::Missing);
    assert(ExtentValidity(true,1280,720,1920,1080)==Guide::ExtentInvalid);
    assert(ExtentValidity(true,1920,1080,1280,720)==Guide::ExtentValid);
    assert(ExtentValidity(true,1920,1080,0,0)==Guide::Unknown);
    // Changing these checks would admit disabled/stale/unproved work.
    assert(ModelAdmission(false,true,true)==Reason::ModelDisabled);
    assert(ModelAdmission(true,false,true)==Reason::EpochChanged);
    assert(ModelAdmission(true,true,false)==Reason::ProofUnavailable);
    assert(ModelAdmission(true,true,true)==Reason::Admitted);
    // A transient failure and recovery later in the same second survive an
    // exhausted healthy sampling budget, preserving their actual frame ids.
    Event healthy;healthy.reason=Reason::Prepared;healthy.phase=Phase::Record;
    BoundedEvents<> priority;
    for(unsigned i=0;i<100;++i){healthy.frame=i+1;priority.TryPush(healthy,100);}
    priority.Drain([](const Event&){});
    Event failure=healthy;failure.frame=700;failure.reason=Reason::RecordFailed;
    assert(priority.TryPush(failure,400));
    healthy.frame=701;assert(priority.TryPush(healthy,401));
    std::vector<Event> transition;
    priority.Drain([&](const Event& row){transition.push_back(row);});
    assert(transition.size()==2 && transition[0].frame==700 && transition[1].frame==701);
    BoundedEvents<> resetPriority;
    for(unsigned i=0;i<100;++i)resetPriority.TryPush(healthy,100);
    resetPriority.Drain([](const Event&){});
    healthy.frame=702;healthy.reset=Source;
    assert(resetPriority.TryPush(healthy,400)); // first reset has its own reserve
    healthy.reset=0;healthy.frame=703;
    assert(!resetPriority.TryPush(healthy,450)); // normal sample is dropped, transition still observed
    healthy.reset=Source;healthy.frame=704;
    assert(resetPriority.TryPush(healthy,500)); // second actual reset uses the remaining reserve
    std::vector<Event> resets;
    resetPriority.Drain([&](const Event& row){resets.push_back(row);});
    assert(resets.size()==2 && resets[0].frame==702 && resets[1].frame==704);
    healthy.reset=0;
    BoundedEvents<> failureFlood;
    unsigned accepted=0;
    for(unsigned i=0;i<1000;++i)accepted+=failureFlood.TryPush(failure,400);
    assert(accepted>0 && accepted<=16 && failureFlood.Dropped()>=984);
    // A backed-up worker cannot let queued healthy samples crowd out the first
    // failure/recovery pair. Critical events replace a normal sample in place.
    BoundedEvents<4> full;
    for(unsigned i=0;i<4;++i){healthy.frame=i+1;assert(full.TryPush(healthy,100));}
    assert(full.TryPush(failure,400));healthy.frame=701;assert(full.TryPush(healthy,401));
    bool foundFailure=false,foundRecovery=false;
    full.Drain([&](const Event& row){foundFailure|=row.frame==700;foundRecovery|=row.frame==701;});
    assert(foundFailure && foundRecovery && full.Dropped()==2);
    // Fixed capacity, admission budget and interval rollover, all real helper behavior.
    e.reset=0;
    BoundedEvents<4,8> ring;
    for(int i=0;i<4;++i){e.frame=i;assert(ring.TryPush(e,0));}
    assert(!ring.TryPush(e,0));assert(ring.Dropped()==1);
    std::vector<Event> drained;ring.Drain([&](const Event& row){drained.push_back(row);});
    assert(drained.size()==4 && drained[0].frame==0 && drained[3].frame==3);
    assert(!ring.TryPush(e,0)); // normal half-budget exhausted; reserves stay available
    ring.Drain([](const Event&){});assert(!ring.TryPush(e,999));
    assert(ring.TryPush(e,1000));ring.Drain([](const Event&){});
    // Consumer formatting/I/O is outside the ring lock; producer stays available.
    assert(ring.TryPush(e,1000));
    ring.Drain([&](const Event&){assert(ring.TryPush(e,1000));});
    struct Snapshot {unsigned a=0,b=0;};
    Lemmylevni::Diagnostics::TrySnapshot<Snapshot> snapshots;
    assert(!snapshots.Read());assert(snapshots.Publish({5,10}));assert(snapshots.Read()->b==10);
    std::atomic<bool> done=false;
    std::thread writer([&]{for(unsigned i=1;i<100000;++i)snapshots.Publish({i,i*2});done=true;});
    while(!done){auto s=snapshots.Read();assert(s->b==s->a*2);}
    writer.join();
    // Hold the real reader mutex during its value copy: Present publication
    // must reject immediately, while preserving the previous coherent sample.
    struct Gate {std::atomic<bool> entered=false,release=false;};
    struct Gated {
        unsigned value=0;Gate* gate=nullptr;
        Gated(unsigned v=0,Gate* g=nullptr):value(v),gate(g){}
        Gated(const Gated& other):value(other.value),gate(other.gate){
            if(gate){gate->entered=true;while(!gate->release)std::this_thread::yield();}
        }
        Gated& operator=(const Gated&)=default;
    };
    Lemmylevni::Diagnostics::TrySnapshot<Gated> contended;
    Gate gate;gate.release=true;assert(contended.Publish({1,&gate}));
    gate.entered=false;gate.release=false;
    auto reader=std::async(std::launch::async,[&]{return contended.Read();});
    while(!gate.entered)std::this_thread::yield();
    auto producer=std::async(std::launch::async,[&]{return contended.Publish({2,nullptr});});
    const bool ready=producer.wait_for(std::chrono::milliseconds(100))==std::future_status::ready;
    gate.release=true;
    assert(ready && !producer.get());assert(reader.get()->value==1);
    // A slow/full diagnostic filesystem cannot grow the trace without bound.
    const std::filesystem::path directory=argv[1];
    std::filesystem::create_directories(directory);
    const auto log=directory/"frames.log";
    assert(AppendBounded(log,"first\n",12));
    assert(AppendBounded(log,"second\n",12));
    assert(std::filesystem::file_size(log)==7);
    assert(std::filesystem::file_size(log.string()+".previous")==6);
    assert(!AppendBounded(log,std::string(13,'x'),12));
    assert(std::filesystem::file_size(log)==7);
    assert(!AppendBounded(directory/"missing"/"file.log","frame\n",12));
    std::cout<<"PASS queue lifetime, bounded frame events/logs, unknown age and coherent snapshots\n";
}
