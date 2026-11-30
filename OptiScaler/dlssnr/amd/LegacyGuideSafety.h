#pragma once
#include "../backend/LegacyFrameHistory.h"
#include <algorithm>
#include <cstdint>
#include <limits>
#include "../../framegen/lifecycle/FrameBundle.h"
#include "../../telemetry/LemmylevniMeasure.h"

namespace AmdPresentExperimental::LegacyGuideSafety {

// A serial is the Context's submitted-frame/fence value, not a count of generated frames.
// Source generation and the owner's guide-history epoch must both survive round trips through a readback.
struct FrameStamp {
    DlssNr::LegacyFrame::SourceStamp source{};
    std::uint64_t epoch=0,serial=0;
    std::uint32_t width=0,height=0;
    FrameLifecycle::FrameIdentity identity{};
    FrameLifecycle::ResetReason boundaryReason=FrameLifecycle::ResetReason::None;
};

// Ten uints, in the same byte order as F5GuideCopyShader's raw UAV.
// lowStructure is diagnostic only: a flat, temporally stable region is not an unsafe vector.
struct Counters {
    std::uint32_t pixels=0,invalid=0,lowStructure=0,weakEvidence=0,rejected=0,unreliable=0;
    // Reasons may overlap. 'invalid' remains the union, not their sum.
    std::uint32_t invalidTargetMotion=0,invalidRawMotion=0,invalidConfidence=0,invalidMask=0;
};
static_assert(sizeof(Counters)==40);

struct RecoveryCounters { std::uint32_t repairedOnly=0,failedRepair=0; };
static_assert(sizeof(RecoveryCounters)==8);

struct ConfidenceThresholds {
    std::uint32_t enter=15,exit=10;
    static ConfidenceThresholds Bounded(std::uint32_t enter,std::uint32_t exit) {
        enter=std::clamp(enter,1u,100u);
        return {enter,(std::min)(exit,enter-1)};
    }
};
struct Sample {
    FrameStamp frame{};
    Counters counters{};
    RecoveryCounters recovery{};
    bool flowValid=false,sceneCut=false;
    ConfidenceThresholds thresholds{};
};
struct Submission {std::uintptr_t fence=0;std::uint64_t value=0;std::uintptr_t queue=0,list=0;};
struct Completion {
    std::uintptr_t fence=0;std::uint64_t value=0;
    bool Reached(std::uint64_t target) const {return fence && target && value!=UINT64_MAX && value>=target;}
};
struct DecisionFences {Completion producer{},cut{};};

enum class Reason {
    Unknown,InvalidSource,UnprovenCompletion,WarmingUp,InvalidStatistics,InvalidMotion,
    SceneCut,LowConfidence,SourceChanged,FutureSample,Stale,Recovering,Ready,Pending
};
struct Decision {
    bool eligible=false,resetHistory=true,currentFrame=false;
    Reason reason=Reason::Unknown;
    std::uint64_t sampleSerial=0,ageFrames=0;
    std::uint32_t cleanSamples=0;
    Counters counters{};
    RecoveryCounters recovery{};
    FrameLifecycle::FrameIdentity confidenceFrame{};
    FrameLifecycle::ResetReason temporalReason=FrameLifecycle::ResetReason::None;
    std::uint64_t observedCompletion=0;
    // Separate from the quality/recovery verdict: continuous finite F5 motion
    // may keep FG history even while the quality gate reports low confidence.
    bool continuityReset=true;
    // FG admission is distinct from the NR/local-history quality warning. A
    // bounded warning keeps the current finite motion; sustained poor evidence
    // holds FG on real frames until confidence recovers. No vector is fabricated.
    bool fgUsable=false,confidenceDegraded=false;
    bool timelineChanged=false,delayedUsable=false;
    FrameStamp sampleFrame{};
    Submission sampleSubmission{};
    ConfidenceThresholds thresholds{};
    std::uint32_t confidenceBadFrames=0,confidenceGoodFrames=0;
};
// CPU-only report. observedTick is the evaluation's monotonic clock stamp;
// zero means no current observation, independently of the submitted-frame sample age.
struct Snapshot {
    std::uintptr_t context=0;
    FrameStamp frame{};
    Decision safety{};
    bool usingF5=false,mfgEligible=false;
    std::uint64_t observedTick=0;
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::Rejection producerStatus=FrameLifecycle::Rejection::IdentityMissing;
};

inline bool Valid(const FrameStamp& frame) {
    return frame.source.identity && frame.source.generation && frame.epoch && frame.serial &&
           frame.serial!=(std::numeric_limits<std::uint64_t>::max)() && frame.width && frame.height;
}
inline bool SameSource(const FrameStamp& a,const FrameStamp& b) {
    return a.source==b.source && a.epoch==b.epoch && a.width==b.width && a.height==b.height &&
           a.identity.sessionGeneration==b.identity.sessionGeneration &&
           a.identity.swapchainGeneration==b.identity.swapchainGeneration && a.identity.viewportId==b.identity.viewportId;
}
inline bool SameFrame(const FrameStamp& a,const FrameStamp& b) {
    return SameSource(a,b) && a.serial==b.serial && a.identity==b.identity;
}
inline bool Proven(const Sample& sample,Submission submission,Completion completion) {
    const auto removed=(std::numeric_limits<std::uint64_t>::max)();
    return submission.fence && submission.fence==completion.fence && submission.value &&
           submission.value!=removed && completion.value!=removed &&
           submission.value==sample.frame.serial && completion.value>=submission.value;
}

// Both recordings were registered after Signal. A completed statistic remains attached to its
// original list, fence and optical input, even when it permits an ordered read of the next pair.
inline bool AcceptPrevious(const Decision& s,const FrameStamp& current,const FrameStamp& previous,
                           Submission submitted,std::uint64_t completed) {
    const auto& measured=s.sampleSubmission;
    return s.fgUsable && !s.currentFrame && s.ageFrames==1 && !s.timelineChanged &&
        (s.reason==Reason::Ready || s.reason==Reason::LowConfidence) &&
        current.boundaryReason==FrameLifecycle::ResetReason::None &&
        Valid(previous) && Valid(current) && SameFrame(s.sampleFrame,previous) && SameSource(previous,current) &&
        previous.serial+1==current.serial && measured.value==previous.serial && submitted.value==current.serial &&
        measured.queue && measured.queue==submitted.queue && measured.fence && measured.fence==submitted.fence &&
        measured.list && submitted.list && s.observedCompletion>=measured.value &&
        s.observedCompletion!=UINT64_MAX && completed!=UINT64_MAX && completed>=measured.value;
}

struct AdmissionCounters {
    struct Counter {
        std::uint64_t total=0,lastLog=0;
        bool Record(std::uint64_t frame) {
            ++total;
            if(total!=1 && frame-lastLog<600)return false;
            lastLog=frame;return true;
        }
    };
    Counter pending,delayed,fallback;
    std::uint64_t lastFrame=0;
    bool Observe(std::uint64_t frame,const Decision& safety,bool eligible) {
        if(!frame || frame==lastFrame)return false;
        lastFrame=frame;
        if(safety.reason==Reason::Pending){
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5Pending);
            return pending.Record(frame);
        }
        if(safety.delayedUsable && eligible){
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5Delayed);
            return delayed.Record(frame);
        }
        if(!eligible && !safety.fgUsable){
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5Withheld);
            return fallback.Record(frame);
        }
        return false;
    }
};

// This policy admits estimated motion; it never promotes it to engine motion or real depth.
// The area thresholds are conservative bypass heuristics, not GPU-measured image-quality scores.
// A pipelined caller may use one completed submitted frame of evidence, explicitly marked as delayed.
class Gate {
    Sample latest_{};
    Submission submission_{};
    std::uint64_t completed_=0;
    std::uint32_t clean_=0,continuity_=0;
    bool haveSample_=false,resumed_=false;
    std::uint32_t confidenceBad_=0,confidenceGood_=0;
    bool confidenceDegraded_=false;
    bool timelineChanged_=false;
    Reason reason_=Reason::Unknown;

    static Reason Classify(const Sample& sample) {
        if(!Valid(sample.frame))return Reason::InvalidSource;
        if(sample.sceneCut)return Reason::SceneCut;
        if(!sample.flowValid)return Reason::WarmingUp;
        const auto& c=sample.counters;
        const auto expected=std::uint64_t(sample.frame.width)*sample.frame.height;
        if(expected!=(std::uint64_t)c.pixels || !c.pixels || c.invalid>c.pixels ||
           c.lowStructure>c.pixels || c.weakEvidence>c.pixels || c.rejected>c.pixels ||
           c.unreliable>c.weakEvidence || c.unreliable>c.rejected ||
           sample.recovery.repairedOnly>c.invalid || sample.recovery.failedRepair>c.invalidTargetMotion ||
           c.invalidTargetMotion>c.invalid || c.invalidRawMotion>c.invalid ||
           c.invalidConfidence>c.invalid || c.invalidMask>c.invalid ||
           std::uint64_t(sample.recovery.repairedOnly)+sample.recovery.failedRepair>c.invalidTargetMotion)
            return Reason::InvalidStatistics;
        // Original target defects remain diagnostic after a validated finite
        // reconstruction. Only complete target-only repair may reach the same
        // quality and recovery checks as an originally valid output.
        const bool repairedTargetOnly=c.invalid==sample.recovery.repairedOnly &&
            c.invalid==c.invalidTargetMotion && !c.invalidRawMotion && !c.invalidConfidence && !c.invalidMask &&
            !sample.recovery.failedRepair;
        if(c.invalid && !repairedTargetOnly)return Reason::InvalidMotion;
        if(std::uint64_t(c.unreliable)*100>=std::uint64_t(c.pixels)*sample.thresholds.enter ||
           std::uint64_t(c.rejected)*100>=std::uint64_t(c.pixels)*98)
            return Reason::LowConfidence;
        return Reason::Ready;
    }
public:
    // Conservative initial policy, not an image-quality measurement. Hysteresis
    // advances only on distinct completed frames from the same source/fence.
    static constexpr std::uint32_t ConfidenceEnterFrames=3,ConfidenceExitFrames=3;
    void Reset(){latest_={};submission_={};completed_=0;clean_=continuity_=0;haveSample_=resumed_=false;reason_=Reason::Unknown;
        confidenceBad_=confidenceGood_=0;confidenceDegraded_=timelineChanged_=false;}

    bool Publish(const Sample& sample,Submission submission,Completion completion) {
        if(!Proven(sample,submission,completion)){
            Reset();reason_=Reason::UnprovenCompletion;return false;
        }
        // Polling the same completion twice must not advance recovery. An older result cannot replace a newer one.
        if(haveSample_ && sample.frame.serial<=latest_.frame.serial)return false;
        const auto next=Classify(sample);
        const bool continuous=haveSample_ && reason_==Reason::Ready && next==Reason::Ready &&
            SameSource(latest_.frame,sample.frame) && submission_.fence==submission.fence && submission_.queue==submission.queue &&
            latest_.frame.serial+1==sample.frame.serial;
        // The existing near-total rejection threshold remains a hard failure.
        // Lesser finite-confidence changes do not break the source's motion pair.
        const bool boundedMotion=(next==Reason::Ready || next==Reason::LowConfidence) &&
            std::uint64_t(sample.counters.rejected)*100<std::uint64_t(sample.counters.pixels)*98;
        const bool sameTimeline=haveSample_ && SameSource(latest_.frame,sample.frame) &&
            submission_.fence==submission.fence && submission_.queue==submission.queue && latest_.frame.serial+1==sample.frame.serial;
        timelineChanged_=!sameTimeline;
        if(!sameTimeline || !boundedMotion){
            confidenceBad_=confidenceGood_=0;confidenceDegraded_=false;
        }
        if(boundedMotion){
            const auto unreliable=std::uint64_t(sample.counters.unreliable)*100;
            const auto pixels=std::uint64_t(sample.counters.pixels);
            if(unreliable>=pixels*sample.thresholds.enter){
                confidenceGood_=0;
                if(confidenceBad_<ConfidenceEnterFrames)++confidenceBad_;
                if(confidenceBad_==ConfidenceEnterFrames)confidenceDegraded_=true;
            }else if(unreliable<=pixels*sample.thresholds.exit){
                confidenceBad_=0;
                if(confidenceGood_<ConfidenceExitFrames)++confidenceGood_;
                if(confidenceGood_==ConfidenceExitFrames)confidenceDegraded_=false;
            }else {
                // The deadband preserves mode, not either consecutive streak.
                confidenceBad_=confidenceGood_=0;
            }
        }
        const bool motionContinuous=haveSample_ && continuity_ && boundedMotion &&
            SameSource(latest_.frame,sample.frame) && submission_.fence==submission.fence && submission_.queue==submission.queue &&
            latest_.frame.serial+1==sample.frame.serial;
        // Preserve the existing two reset-bearing inputs after a hard break.
        continuity_=boundedMotion ? (motionContinuous ? (continuity_<3 ? continuity_+1 : 3u) : 1u) : 0u;
        const auto priorClean=clean_;
        clean_=next==Reason::Ready ? (continuous ? (clean_<2 ? clean_+1 : 2u) : 1u) : 0u;
        resumed_=clean_==2 && (!continuous || priorClean<2);
        latest_=sample;submission_=submission;completed_=completion.value;reason_=next;haveSample_=true;return true;
    }

    Decision Evaluate(const FrameStamp& current,bool currentFlowValid=true) const {
        Decision out;
        out.reason=reason_;out.cleanSamples=clean_;
        out.confidenceDegraded=confidenceDegraded_;
        out.timelineChanged=timelineChanged_;
        out.confidenceBadFrames=confidenceBad_;out.confidenceGoodFrames=confidenceGood_;
        if(haveSample_){
            out.sampleFrame=latest_.frame;out.sampleSubmission=submission_;out.thresholds=latest_.thresholds;
            out.confidenceFrame=latest_.frame.identity;out.observedCompletion=completed_;
            out.sampleSerial=latest_.frame.serial;out.counters=latest_.counters;out.recovery=latest_.recovery;
            if(current.serial>=latest_.frame.serial)out.ageFrames=current.serial-latest_.frame.serial;
            out.currentFrame=SameFrame(current,latest_.frame);
        }
        if(!Valid(current)){out.reason=Reason::InvalidSource;return out;}
        if(!currentFlowValid){out.reason=Reason::WarmingUp;return out;}
        if(!haveSample_)return out;
        if(!SameSource(current,latest_.frame) || (out.ageFrames==0 && current.serial==latest_.frame.serial && !out.currentFrame)){
            out.reason=Reason::SourceChanged;return out;
        }
        if(latest_.frame.serial>current.serial){out.reason=Reason::FutureSample;return out;}
        if(out.ageFrames>1){out.reason=Reason::Stale;return out;}
        if(reason_==Reason::Ready || reason_==Reason::LowConfidence || reason_==Reason::InvalidMotion)
            out.continuityReset=continuity_<3;
        out.fgUsable=!confidenceDegraded_ && (reason_==Reason::Ready || reason_==Reason::LowConfidence) &&
            std::uint64_t(out.counters.rejected)*100<std::uint64_t(out.counters.pixels)*98;
        if(reason_!=Reason::Ready)return out;
        if(clean_<2){out.reason=Reason::Recovering;return out;}
        out.eligible=true;out.resetHistory=resumed_;return out;
    }
};
}
