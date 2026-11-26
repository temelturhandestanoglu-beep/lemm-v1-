#pragma once
#include "../../framegen/lifecycle/FrameBundle.h"
#include <bit>

namespace AmdPresentExperimental::MotionEvidence {
using namespace FrameLifecycle;

inline unsigned RemainingMs(unsigned budget,std::uint64_t beginNs,std::uint64_t nowNs) {
    if(nowNs<beginNs)return 0;
    const auto elapsed=(nowNs-beginNs)/1000000u;
    return elapsed>=budget?0u:budget-static_cast<unsigned>(elapsed);
}

// The producer records both identities where it actually advances the optical pair.
// Render IDs may be globally interleaved across swapchains. Consecutive local guide
// submissions and source/epoch are independently checked by the producer.
inline Rejection Validate(const MotionEstimate& estimate,const FrameIdentity& current,
                          std::uintptr_t queue,std::uint64_t completed,
                          std::uint64_t resourceGeneration,std::uint64_t descriptorGeneration) {
    if(!estimate.previous.Valid() || estimate.current!=current || estimate.previous.renderFrameId>=current.renderFrameId ||
       estimate.previous.sessionGeneration!=current.sessionGeneration ||
       estimate.previous.swapchainGeneration!=current.swapchainGeneration ||
       estimate.previous.viewportId!=current.viewportId)return Rejection::FrameMismatch;
    if(!estimate.motion.commandList || !estimate.motion.recordingGeneration)return Rejection::ProducerUnsubmitted;
    const auto reason=FrameLifecycle::Validate(current,estimate.motion,{queue,completed,resourceGeneration,descriptorGeneration,true});
    if(reason!=Rejection::None)return reason;
    if(estimate.source==MotionSource::F5) {
        const auto& c=estimate.confidence;
        if(!c.available || !c.finite || c.identity!=current || (std::bit_cast<std::uint32_t>(c.rejectedFraction)&0x7f800000u)==0x7f800000u ||
           c.rejectedFraction<0.f || c.rejectedFraction>1.f || c.completedFenceValue==UINT64_MAX ||
           c.completedFenceValue<estimate.motion.completionValue)return Rejection::FrameMismatch;
    }
    return estimate.source==MotionSource::None?Rejection::ResourceMissing:Rejection::None;
}

inline bool NativePairReady(const FrameIdentity& current,const ResourceReceipt& motion,const ResourceReceipt& depth,
                            std::uintptr_t queue,std::uint64_t mvCompleted,std::uint64_t depthCompleted) {
    return motion.nativeGameSource && depth.nativeGameSource && motion.resource!=depth.resource &&
        motion.commandList && depth.commandList && motion.recordingGeneration && depth.recordingGeneration &&
        FrameLifecycle::Validate(current,motion,{queue,mvCompleted,motion.resourceGeneration,motion.descriptorGeneration,true})==Rejection::None &&
        FrameLifecycle::Validate(current,depth,{queue,depthCompleted,depth.resourceGeneration,depth.descriptorGeneration,true})==Rejection::None;
}
}
