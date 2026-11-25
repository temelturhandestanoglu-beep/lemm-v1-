
#include <cstdint>
#include <iostream>
#include <memory>
#include <array>
#include <vector>
#include <mutex>
#include <functional>
#include "OptiScaler/dlssnr/amd/PreSrSubmissionState.h"
#include "OptiScaler/dlssnr/backend/NrLiveSwitch.h"
using UINT64=std::uint64_t;
struct ID3D12CommandList {};
struct Fence {UINT64 completed=0;UINT64 GetCompletedValue()const{return completed;}};
struct Pool {
 struct Slot {
  AmdPreSr::PreSrSubmission::State state;
  ID3D12CommandList* game=nullptr;
  bool inFlight=false,runtimeRecorded=false,submitted=false;
  unsigned recycledSeen=0;
  std::unique_ptr<Fence> fence=std::make_unique<Fence>();
 };
 std::array<std::unique_ptr<Slot>,3> slots;
 std::vector<std::unique_ptr<Slot>> parked;
 std::mutex mutex;
 struct {unsigned recycledCalls=0,recycledMatches=0;}events;
 template<class F> void Each(F&& f) {
        for(auto& s:slots)if(s)f(*s);
        for(auto& s:parked)if(s)f(*s);
    }
 bool Quiescent() {
        std::lock_guard lock(mutex);bool ready=true;
        Each([&](const Slot& s){
            if(s.inFlight || s.state.lifetime.poisoned){ready=false;return;}
            const auto target=s.state.lifetime.target;
            if(target){const auto completed=s.fence?s.fence->GetCompletedValue():UINT64_MAX;
                if(completed==UINT64_MAX || completed<target)ready=false;}
            else {
                // Successful Reset/final Release can cancel a recording before
                // it ever reaches a queue. Its sealed, fully reset lease is
                // already reusable; no covering fence exists or is required.
                // Keep submitted/unknown work blocked, including failed signals.
                const auto& lease=s.state.lifetime;
                const bool cancelled=!s.submitted && lease.recorded && lease.CanReuse(0);
                if((s.runtimeRecorded || s.submitted) && !cancelled)ready=false;
            }
        });return ready;
    }
 void Recycled(ID3D12CommandList* list) {
        std::lock_guard lock(mutex);
        ++events.recycledCalls;
        Each([&](Slot& s){if(s.game==list) {s.state.lifetime.Reset(1,true);++s.recycledSeen;++events.recycledMatches;}});
    }
};
unsigned checks=0,failures=0;
void Need(bool accepted,const char* name) {
 ++checks;
 std::cout<<(accepted?"PASS ":"FAIL ")<<name<<'\n';
 if(!accepted)++failures;
}
Pool::Slot& Add(Pool& p,ID3D12CommandList& game,bool parked=false) {
 auto slot=std::make_unique<Pool::Slot>();slot->game=&game;slot->runtimeRecorded=true;
 slot->state.lifetime.Record(1);slot->state.lifetime.Seal(1);
 auto* result=slot.get();
 if(parked)p.parked.push_back(std::move(slot));else p.slots[0]=std::move(slot);
 return *result;
}
void Scenario(const char* name,bool expected,std::function<void(Pool&,Pool::Slot&,ID3D12CommandList&)> arrange) {
 Pool pool;ID3D12CommandList game;auto& slot=Add(pool,game);
 arrange(pool,slot,game);Need(pool.Quiescent()==expected,name);
}
int main() {
 Scenario("unsubmitted unreset model recording blocks",false,[](auto&,auto&,auto&){});
 Scenario("successful exact Reset releases only transition veto",true,[](auto& p,auto&,auto& g){p.Recycled(&g);});
 Scenario("wrong-list Reset does not prove cancellation",false,[](auto& p,auto&,auto&){ID3D12CommandList other;p.Recycled(&other);});
 Scenario("failed Reset does not prove cancellation",false,[](auto&,auto& s,auto&){s.state.lifetime.Reset(1,false);});
 Scenario("partial Reset mask is insufficient",false,[](auto&,auto& s,auto&){s.state.lifetime.requiredMask=3;s.state.lifetime.Reset(1,true);});
 Scenario("unsealed lifetime is not cancellation evidence",false,[](auto& p,auto& s,auto& g){p.Recycled(&g);s.state.lifetime.sealed=false;});
 Scenario("missing recording provenance remains unknown",false,[](auto&,auto& s,auto&){s.state.lifetime={};});
 Scenario("missing required mask remains unknown",false,[](auto& p,auto& s,auto& g){p.Recycled(&g);s.state.lifetime.requiredMask=0;});
 Scenario("poison overrides successful cancellation",false,[](auto& p,auto& s,auto& g){p.Recycled(&g);s.state.lifetime.Poison();});
 Scenario("in-flight overrides successful cancellation",false,[](auto& p,auto& s,auto& g){p.Recycled(&g);s.inFlight=true;});
 Scenario("submitted without a covering fence stays unknown",false,[](auto& p,auto& s,auto& g){p.Recycled(&g);s.submitted=true;});
 Scenario("no private runtime recording retains old transition semantics",true,[](auto&,auto& s,auto&){s.runtimeRecorded=false;});
 Scenario("Begin attempted but never submitted can be cancelled",true,[](auto& p,auto& s,auto& g){s.state.attempted=true;p.Recycled(&g);});
 Scenario("unfinished actual fence blocks even after Reset",false,[](auto& p,auto& s,auto& g){s.submitted=true;s.state.lifetime.Signal(9,true);s.fence->completed=8;p.Recycled(&g);});
 Scenario("completed actual fence admits transition before late Reset",true,[](auto&,auto& s,auto&){s.submitted=true;s.state.lifetime.Signal(9,true);s.fence->completed=9;});
 Scenario("device-removed fence never proves submitted work done",false,[](auto&,auto& s,auto&){s.submitted=true;s.state.lifetime.Signal(9,true);s.fence->completed=UINT64_MAX;});
 Scenario("missing actual fence stays unknown",false,[](auto&,auto& s,auto&){s.submitted=true;s.state.lifetime.Signal(9,true);s.fence.reset();});
 {Pool p;ID3D12CommandList g;auto& s=Add(p,g,true);p.Recycled(&g);
  const auto reset=s.state.lifetime.resetMask;const auto count=s.recycledSeen;
  Need(p.Quiescent(),"cancelled parked slot uses the same transition proof");
  Need(s.runtimeRecorded&&s.state.lifetime.recorded&&s.state.lifetime.resetMask==reset&&s.recycledSeen==count,
       "Quiescent query does not erase records or reset resources");
  ID3D12CommandList active;Add(p,active);Need(!p.Quiescent(),"one live ring record vetoes cancelled parked records");
  p.Recycled(&active);Need(p.Quiescent(),"all ring and parked records can finish without a new Reserve");
 }
 using namespace DlssNr::Backend;
 for(const auto target:{Kind::Daniel,Kind::Off}) {
  Pool p;ID3D12CommandList g;Add(p,g);Live::Owner owner;owner.Follow({11,1});
  const auto ready=[](auto){return Live::Preparation::Ready;};
  Need(owner.Advance({Kind::Mochizuki,1},true,ready),"initial owner starts");
  Need(!owner.Advance({target,2},p.Quiescent(),ready)&&owner.Draining(),"live recording requires drain");
  p.Recycled(&g);const auto epoch=owner.Epoch();
  Need(owner.Advance({target,2},p.Quiescent(),ready)&&owner.Active()==target&&!owner.Draining()&&owner.Epoch()>epoch,
       target==Kind::Off?"cancelled recording permits Off without new reservation":"cancelled recording permits Daniel without new reservation");
 }
 std::cout<<"checks="<<checks<<" failures="<<failures<<'\n';return failures?1:0;
}
