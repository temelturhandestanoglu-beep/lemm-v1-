#include "OptiScaler/framegen/lifecycle/FrameBundle.h"
#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"
#include <cassert>
#include <cstdio>
#include <vector>
using namespace FrameLifecycle;
int main()
{
    const FrameIdentity id{3,17,23,4,9};
    ResourceReceipt r;
    r.identity=id; r.resource=101; r.producerQueue=201; r.completionFence=301;
    r.completionValue=7; r.resourceGeneration=4; r.descriptorGeneration=4;
    r.trackedState=8; r.expectedState=8; r.stateKnown=true; r.submitted=true;
    r.lifetime=ResourceLifetime::Owned;
    UseContext c{201,7,4,4,false};
    assert(Validate(id,r,c)==Rejection::None);
    c.completedValue=6; c.requireCompleted=true;
    assert(Validate(id,r,c)==Rejection::ProducerPending);
    c.requireCompleted=false;
    assert(Validate(id,r,c)==Rejection::None); // already submitted same-queue order
    c.consumerQueue=202;
    assert(Validate(id,r,c)==Rejection::ProducerPending);
    c.completedValue=7;
    assert(Validate(id,r,c)==Rejection::None);
    c.completedValue=UINT64_MAX;
    assert(Validate(id,r,c)==Rejection::DeviceRemoved);
    c.completedValue=7;
    auto bad=r; --bad.identity.renderFrameId;
    assert(Validate(id,bad,c)==Rejection::FrameMismatch);
    bad=r; --bad.identity.swapchainGeneration;
    assert(Validate(id,bad,c)==Rejection::GenerationMismatch);
    bad=r; --bad.identity.sessionGeneration;
    assert(Validate(id,bad,c)==Rejection::GenerationMismatch);
    bad=r; ++bad.identity.viewportId;
    assert(Validate(id,bad,c)==Rejection::FrameMismatch);
    bad=r; ++bad.identity.presentId;
    assert(Validate(id,bad,c)==Rejection::FrameMismatch);
    bad=r; --bad.descriptorGeneration;
    assert(Validate(id,bad,c)==Rejection::DescriptorStale);
    bad=r; --bad.resourceGeneration;
    assert(Validate(id,bad,c)==Rejection::ResourceStale);
    bad=r; bad.trackedState=16;
    assert(Validate(id,bad,c)==Rejection::StateMismatch);
    bad=r; bad.stateKnown=false;
    assert(Validate(id,bad,c)==Rejection::StateUnknown);
    bad=r; bad.submitted=false;
    assert(Validate(id,bad,c)==Rejection::ProducerUnsubmitted);
    bad=r; bad.completionFence=0;
    assert(Validate(id,bad,c)==Rejection::FenceMissing);
    bad=r; bad.resource=0;
    assert(Validate(id,bad,c)==Rejection::ResourceMissing);
    bad=r; bad.lifetime=ResourceLifetime::SdkCopy;
    bad.completionFence=0; bad.completionValue=0;
    c.consumerQueue=201; c.completedValue=0;
    assert(Validate(id,bad,c)==Rejection::None); // verified SDK ONLY_NOW copy
    c.consumerQueue=202;
    assert(Validate(id,bad,c)==Rejection::FenceMissing);

    Ledger<2> ledger;
    auto pending=id; pending.presentId=0;
    assert(ledger.Open(pending));
    r.identity=pending;
    assert(ledger.Put(pending,ResourceRole::Depth,r));
    assert(ledger.BindPresent(pending,23));
    assert(!ledger.BindPresent(pending,23));
    assert(ledger.Find(id)->identity==id);
    assert(ledger.Find(id)->Get(ResourceRole::Depth).identity==id);
    assert(ledger.Consume(id));
    assert(!ledger.Consume(id));
    auto newer=pending; ++newer.renderFrameId;
    assert(ledger.Open(newer));
    auto third=newer; ++third.renderFrameId;
    assert(ledger.Open(third)); // consumed entry can be replaced
    auto fourth=third; ++fourth.renderFrameId;
    assert(!ledger.Open(fourth)); // do not evict live bundles under pressure
    ledger.Invalidate(3,5);
    assert(!ledger.Find(newer));
    assert(ledger.Open(fourth));

    OwnerRegistry<2> owners;
    auto owner=owners.Claim(1000,2000,11);
    assert(owner && owner->generation==1);
    assert(!owners.Claim(1000,2001,11));
    assert(!owners.Claim(1000,2000,12));
    assert(owners.Claim(1000,2000,11)->session==owner->session);
    auto frame=owners.Frame(1000,17,23,9);
    assert(frame && frame->swapchainGeneration==1);
    assert(owners.AddAlias(1001,1000));
    assert(owners.Frame(1001,17,23,9)==frame);
    assert(!owners.AddAlias(1000,9999));
    assert(!owners.EnterPresent(1000,2001));
    assert(owners.EnterPresent(1000,2000));
    assert(!owners.EnterPresent(1000,2000));
    assert(!owners.Renew(1000,2000));
    owners.LeavePresent(1000,2000);
    assert(owners.EnterMaintenance(1000,2000));
    assert(!owners.EnterPresent(1000,2000));
    assert(!owners.Frame(1000,17,23,9));
    assert(owners.Renew(1000,2000)); // includes format-only resize
    owners.LeaveMaintenance(1000,2000);
    assert(owners.Frame(1000,17,23,9)->swapchainGeneration==2);
    assert(!owners.Remove(1000,2001));
    assert(owners.Remove(1000,2000));
    assert(!owners.Frame(1001,17,23,9));
    auto reused=owners.Claim(1000,2001,11);
    assert(reused && reused->session!=owner->session);
    assert(TemporalController::ResetHistory(ResetReason::SceneCut));
    assert(TemporalController::ResetHistory(ResetReason::SwapchainGenerationChanged));
    assert(!TemporalController::ResetHistory(ResetReason::LowMotionConfidence));

    int released=0;
    RetirementQueue<2> retirement;
    assert(retirement.Add(301,7,[&]{++released;}));
    assert(retirement.Add(302,9,[&]{released+=10;}));
    assert(!retirement.Add(303,1,[&]{released+=100;}));
    retirement.Poll([](uintptr_t f){return f==301?6ull:8ull;});
    assert(released==0);
    retirement.Poll([](uintptr_t f){return f==301?7ull:UINT64_MAX;});
    assert(released==1 && retirement.Pending()==1); // removed never recycled
    assert(retirement.DeviceRemoved());
    retirement.Poll([](uintptr_t){return 9ull;});
    assert(released==1); // quarantined on loss, never revived by reused fence address
    retirement.ReleaseRemoved();
    assert(released==11);
    slxefg::SlFrameTable<4> sl;
    sl.Reset(1);sl.SetScope(30,7);
    auto exact=sl.Open(0,99,8);
    assert(exact && exact->bundle.identity==FrameIdentity({30,99,0,7,0}));
    sl.ConstantsFor(exact->key,{true,1,1,0});
    slxefg::Resource depth;depth.identity=55;depth.rect={0,0,10,10};
    depth.receipt.identity=exact->bundle.identity;depth.receipt.resource=55;
    assert(sl.ResourceFor(exact->key,0,depth));
    slxefg::Resource mv=depth;mv.identity=56;mv.receipt.resource=56;
    assert(sl.ResourceFor(exact->key,1,mv));
    assert(sl.MarkPresent(99));
    auto taken=sl.TakePresent();
    assert(taken && taken->bundle.identity==FrameIdentity({30,99,99,7,0}));
    assert(taken->bundle.Get(ResourceRole::Depth).identity==taken->bundle.identity);
    assert(taken->bundle.constants.identity==taken->bundle.identity && taken->bundle.pcl.marked);
    sl.ResetSource(2);sl.SetScope(30,8);
    auto resized=sl.Open(0,100,9);
    assert(resized && !sl.ResourceFor(resized->key,0,depth)); // full identity, not pointer equality
    assert(!ImportedFrame());
    assert(BeginImportedFrame(id));
    assert(ImportedFrame()==id);
    assert(!BeginImportedFrame(id)); // nested request cannot overwrite its parent
    EndImportedFrame();
    assert(!ImportedFrame());
    assert(!BeginImportedFrame({}));
    std::puts("PASS exact frame, queue/order/fence/state/descriptor, ledger, owner and retirement contracts");
}
