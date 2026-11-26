#include <cassert>
#include <iostream>
#include "../OptiScaler/framegen/lifecycle/FrameBundle.h"
#if __has_include("../OptiScaler/dlssnr/amd/MotionEvidence.h")
#include "../OptiScaler/dlssnr/amd/MotionEvidence.h"
using namespace AmdPresentExperimental;
using namespace FrameLifecycle;
int main() {
    assert(MotionEvidence::RemainingMs(16,0,9000000u)==7);
    assert(MotionEvidence::RemainingMs(16,0,16000000u)==0);
    assert(MotionEvidence::RemainingMs(0,0,0)==0);
    FrameIdentity a{3,121,42,5,0}, b{3,122,43,5,0};
    ResourceReceipt receipt{b,17,8,7,6,5,1,9};
    receipt.recordingGeneration=4;
    receipt.lifetime=ResourceLifetime::Owned;receipt.stateKnown=receipt.submitted=true;
    MotionEstimate estimate{a,b,receipt,MotionSource::F5,{b,5,0.14f,true,true},false};
    assert(MotionEvidence::Validate(estimate,b,8,5,1,9)==Rejection::None);
    for(unsigned delay:{50,100,250,1000}) {
        for(unsigned elapsed=0;elapsed<delay;++elapsed)
            assert(MotionEvidence::Validate(estimate,b,8,4,1,9)==Rejection::ProducerPending);
        assert(MotionEvidence::Validate(estimate,b,8,5,1,9)==Rejection::None);
    }
    assert(MotionEvidence::Validate(estimate,b,11,4,1,9)==Rejection::ProducerPending);
    assert(MotionEvidence::Validate(estimate,b,11,UINT64_MAX,1,9)==Rejection::DeviceRemoved);
    auto bad=estimate;bad.current=a;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)!=Rejection::None);
    bad=estimate;bad.motion.commandList=0;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)==Rejection::ProducerUnsubmitted);
    bad=estimate;bad.motion.recordingGeneration=0;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)==Rejection::ProducerUnsubmitted);
    bad=estimate;bad.confidence.identity=a;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)!=Rejection::None);
    bad=estimate;bad.previous.viewportId=1;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)!=Rejection::None);
    assert(MotionEvidence::Validate(estimate,b,8,5,1,10)==Rejection::DescriptorStale);
    bad=estimate;bad.confidence.rejectedFraction=0.f/0.f;
    assert(MotionEvidence::Validate(bad,b,8,5,1,9)!=Rejection::None);
    auto depth=receipt;
    assert(!MotionEvidence::NativePairReady(b,receipt,depth,8,5,5));
    receipt.nativeGameSource=depth.nativeGameSource=true;depth.resource=18;
    assert(MotionEvidence::NativePairReady(b,receipt,depth,8,5,5));
    auto invalidDepth=depth;invalidDepth.recordingGeneration=0;
    assert(!MotionEvidence::NativePairReady(b,receipt,invalidDepth,8,5,5));
    auto invalidMotion=receipt;invalidMotion.commandList=0;
    assert(!MotionEvidence::NativePairReady(b,invalidMotion,depth,8,5,5));
    depth.identity=a;assert(!MotionEvidence::NativePairReady(b,receipt,depth,8,5,5));
    assert(!TemporalController::ResetHistory(ResetReason::LowMotionConfidence));
    assert(TemporalController::ResetHistory(ResetReason::SceneCut));
    std::cout<<"PASS paired identity, current confidence, finite fraction, device loss, producer delay, native priority\n";
}
#else
int main(){std::cerr<<"Missing motion admission with producer and pair identity\n";return 1;}
#endif
