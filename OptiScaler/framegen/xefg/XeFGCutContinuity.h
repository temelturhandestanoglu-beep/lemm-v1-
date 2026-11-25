#pragma once
#include "XeFGFrameAdmission.h"
#include <mutex>
#include "../../dlssnr/backend/LegacyFrameHistory.h"
namespace xefg {
struct SceneCutEvidence {
    DlssNr::LegacyFrame::SourceStamp source{};
    std::uint64_t guideEpoch=0,submitSerial=0;
};
enum class GuideQuality { Ready, Unreliable, CleanRecovery };
struct SourceFrame {
    std::uintptr_t owner=0;
    DlssNr::LegacyFrame::SourceStamp source{};
    std::uint64_t guideEpoch=0,sourceSequence=0,submitSerial=0,cutSerial=0;
    GuideQuality quality=GuideQuality::Ready;
};
inline bool CurrentFfxCut(unsigned history){return (history & 1u)!=0;}
inline bool CurrentCut(const SourceFrame& current,const SceneCutEvidence& cut){
    return current.source.identity && current.source.generation && current.guideEpoch && current.submitSerial &&
        cut.source==current.source && cut.guideEpoch==current.guideEpoch && cut.submitSerial==current.submitSerial;
}
inline bool ChooseXeFGReset(const SourceFrame& last,const SourceFrame& current,const SceneCutEvidence& cut){
    const bool same=last.owner==current.owner && last.source==current.source && last.guideEpoch==current.guideEpoch;
    const bool freshCut=CurrentCut(current,cut) && (!same || cut.submitSerial>last.cutSerial);
    return freshCut || (last.owner && (!same || current.sourceSequence!=last.sourceSequence+1 || current.submitSerial<=last.submitSerial));
}
// One bounded native source owner. Independent of SDK IDs and global NR provenance.
// The metadata mutex is held only inside these methods, never across external calls.
// SDK/tag work additionally requires the actually acquired outer FG ownership lease.
class CutContinuity {
    std::mutex mutex_;
    SourceFrame accepted_{},candidate_{};
    FrameKey key_{};
    std::uintptr_t owner_=0;
    DlssNr::LegacyFrame::SourceStamp source_{};
    std::uint64_t epoch_=0,sequence_=0;
    bool pending_=false,open_=false,candidateValid_=false;
    bool acceptedReset_=false,candidateReset_=false;
public:
    std::uint64_t Begin(std::uintptr_t owner,std::uint64_t epoch,DlssNr::LegacyFrame::SourceStamp source){
        std::lock_guard lock(mutex_);
        if(open_)pending_=true;
        if(owner!=owner_ || epoch!=epoch_ || source!=source_){sequence_=0;pending_=pending_ || accepted_.owner!=0;}
        owner_=owner;epoch_=epoch;source_=source;candidateValid_=candidateReset_=false;open_=true;
        if(++sequence_==0){++sequence_;pending_=true;}
        return sequence_;
    }
    bool Prepare(const FrameKey& key,SourceFrame current,const SceneCutEvidence& cut){
        std::lock_guard lock(mutex_);
        if(!open_ || !owner_ || !epoch_ || key.epoch!=epoch_ || current.owner!=owner_ ||
           current.source!=source_ || current.sourceSequence!=sequence_ || !current.guideEpoch || !current.submitSerial)
            return current.quality!=GuideQuality::Ready;
        const bool seeded=acceptedReset_ && accepted_.owner==current.owner && accepted_.source==current.source &&
            accepted_.guideEpoch==current.guideEpoch && accepted_.sourceSequence==current.sourceSequence-1 &&
            accepted_.submitSerial==current.submitSerial-1;
        // The SDK keeps the real input of a reset frame. A freshly qualified
        // motion pair can use that seed even while F5's general gate recovers.
        const bool reset=pending_ || ChooseXeFGReset(accepted_,current,cut) || current.quality==GuideQuality::Unreliable ||
            (current.quality==GuideQuality::CleanRecovery && !seeded);
        pending_=reset;
        current.cutSerial=CurrentCut(current,cut)?cut.submitSerial:
            (accepted_.source==current.source && accepted_.guideEpoch==current.guideEpoch?accepted_.cutSerial:0);
        candidate_=current;key_=key;candidateValid_=true;candidateReset_=false;return reset;
    }
    void RecordSdkReset(const FrameKey& key){
        std::lock_guard lock(mutex_);
        if(candidateValid_ && key==key_)candidateReset_=true;
    }
    void ForgetResetSeed(){
        std::lock_guard lock(mutex_);
        acceptedReset_=candidateReset_=false;
    }
    bool Acknowledge(const FrameKey& key,std::uintptr_t owner,std::uint64_t epoch,bool prepared,long originalResult,
                     bool sdkRetainedReset=false){
        std::lock_guard lock(mutex_);
        if(!candidateValid_ || !prepared || originalResult!=0 || owner!=owner_ || epoch!=epoch_ ||
           key.epoch!=epoch_ || key!=key_)return false;
        accepted_=candidate_;acceptedReset_=candidateReset_ && sdkRetainedReset;
        pending_=open_=candidateValid_=candidateReset_=false;return true;
    }
};
}
