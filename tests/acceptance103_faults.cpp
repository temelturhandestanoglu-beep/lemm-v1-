#include "OptiScaler/framegen/lifecycle/FrameBundle.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <thread>
using namespace FrameLifecycle;

int main(int argc,char** argv)
{
    if(argc!=2)return 2;
    const char* name=argv[1];
    auto is=[&](const char* id){return std::strcmp(name,id)==0;};
    if(!(is("F01")||is("F02")||is("F03")||is("F04")||is("F05")||is("F06")||is("F12")))return 2;
    Ledger<4> ledger;
    OwnerRegistry<1> owners;
    auto owner=owners.Claim(100,200,1);
    assert(owner);
    int strikes=0,healthy=0,forwards=0;
    for(int frame=1;frame<=1001;++frame) {
        const auto current=*owners.Frame(100,frame,0,7);
        assert(ledger.Open(current));
        ResourceReceipt depth{};depth.identity=current;depth.resource=501;depth.producerQueue=201;
        depth.completionFence=301;depth.completionValue=frame;depth.resourceGeneration=depth.descriptorGeneration=current.swapchainGeneration;
        depth.submitted=depth.stateKnown=true;
        auto motion=depth;motion.resource=502;
        UseContext use{202,static_cast<uint64_t>(frame),current.swapchainGeneration,current.swapchainGeneration,true};
        const bool inject=frame%500==0;
        if(inject && is("F01"))--depth.identity.renderFrameId;
        if(inject && is("F02"))--motion.identity.renderFrameId;
        if(inject && is("F06"))--motion.descriptorGeneration;
        if(inject && (is("F05")||is("F12")))--use.completedValue;
        Rejection reason=Validate(current,depth,use);
        if(reason==Rejection::None)reason=Validate(current,motion,use);
        if(inject && is("F04")) {
            assert(owners.Renew(100,200));
            auto later=*owners.Frame(100,frame,0,7);
            ledger.Invalidate(later.sessionGeneration,later.swapchainGeneration);
            assert(!ledger.Find(current));
            reason=Validate(later,depth,use);
        }
        if(inject && is("F12")){
            int resets=0;
            RetirementQueue<1> queue;
            assert(queue.Add(depth.completionFence,depth.completionValue,[&]{++resets;}));
            queue.Poll([&](uintptr_t){return use.completedValue;});
            assert(resets==0 && queue.Pending()==1);
            queue.Poll([&](uintptr_t){return depth.completionValue;});
            assert(resets==1 && queue.Pending()==0);
        }
        if(reason==Rejection::None) {
            assert(ledger.Put(current,ResourceRole::Depth,depth)&&ledger.Put(current,ResourceRole::Motion,motion));
            assert(ledger.BindPresent(current,frame));
            auto presented=current;presented.presentId=frame;
            assert(ledger.Consume(presented));
            if(inject && is("F03")) {
                assert(!ledger.Consume(presented));
                reason=Rejection::DuplicatePresent;
            }
        }
        if(inject) {
            auto expected=(is("F01")||is("F02"))? Rejection::FrameMismatch : is("F03")?Rejection::DuplicatePresent :
                is("F04")? Rejection::GenerationMismatch : is("F06")?Rejection::DescriptorStale : Rejection::ProducerPending;
            assert(reason==expected);
            std::printf("%s frame=%d reason=%s\n",name,frame,Name(reason));++strikes;
            // The real frame owns one forward, including at a failed generated-frame opportunity.
            ledger.Clear();
        } else {assert(reason==Rejection::None);++healthy;}
        assert(owners.EnterPresent(100,200));++forwards;assert(!owners.EnterPresent(100,200));
        owners.LeavePresent(100,200);
    }
    assert(strikes==2 && healthy==999 && forwards==1001);
    std::printf("PASS %s healthy=%d forwards=%d\n",name,healthy,forwards);
}
