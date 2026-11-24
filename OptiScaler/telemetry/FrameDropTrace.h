#pragma once
#include "GpuTimingPlan.h"
#include "GuideStage.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <chrono>
#include <mutex>

// Bounded CPU-side evidence for the legacy bridge. No graphics calls, disk I/O,
// sleep, or inference of physical scanout is performed by this recorder.
namespace Lemmylevni::Telemetry::FrameDrop
{
inline constexpr std::size_t Capacity=512, PostFrames=32;
enum class Provider : unsigned { None=0, ANR=1, XeFG=2, Daniel=3 };
enum class Failure : unsigned { None, Setup, SharedBuffer, SourceCopy, QueueWait, Copy,
    PresentWait, GuideSuspension, VisiblePresent, DeviceLost, Other };
enum class Trigger : unsigned { None, SourceRateDrop, SdkRateDrop, BridgeFailure };
struct Frame
{
    std::uintptr_t owner=0,providerContext=0;
    std::uint64_t source=0,generation=0,sequence=0,providerFrame=0;
    double atMs=0;
    Provider provider=Provider::None;
    bool nrRequested=false,fgRequested=false,f5=false,realDepth=false;
    bool guideValid=false,historyReset=false,qualityWarning=false,visibleAccepted=false;
    GuideStage guideStage=GuideStage::NotRequested;
    bool preparedMotion=false,preparedDepth=false;
    std::uint64_t guideSubmitSerial=0;
    int guideReason=-1;
    std::uint64_t guideAge=0;
    // Fenced safety evidence may be one submitted frame old. These are observed
    // samples, not a unique-pixel total or a same-frame GPU completion claim.
    bool guideRecoveryKnown=false;
    std::uint64_t guideSampleSerial=0,guideEpoch=0;
    std::uint32_t guideCounterPixels=0,guideInvalidPixels=0,guideTargetInvalidPixels=0;
    std::uint32_t guideRepairedPixels=0,guideRepairFailedPixels=0;
    double cpuTotalMs=-1,allocatorWaitMs=-1,sourceWaitMs=-1,copyRecordMs=-1;
    double guideCpuMs=-1,nrCpuMs=-1,nrWaitMs=-1,visiblePresentMs=-1;
    // ANR/Daniel use cached output-rate observations; XeFG supplies the count from the
    // exact existing per-Present query. Neither value means displayed FPS.
    double sdkFps=-1,sdkObservedAt=-1;
    // Existing CPU request/acceptance state, not an applied/generated multiplier.
    int xeRequestedInterpolations=-1,xeAcceptedInterpolations=-1;
    bool xeDynamicKnown=false,xeDynamicRequested=false;
    int sdkQueued=-1,sdkResult=0;
    bool sdkResultKnown=false;
    // Explicit Daniel receipts only; discovery, evaluation and presentation are distinct.
    bool danielEvalKnown=false,danielEvalSucceeded=false;
    int danielRequestedInterpolations=-1;
    std::int64_t danielGenerated=-1,danielPresented=-1;
    std::int64_t presentResult=0,visibleResult=0;
    bool visibleResultKnown=false;
    Failure failure=Failure::None;
};
inline bool RecoveryKnown(const Frame& f)
{
    return f.f5 && f.guideRecoveryKnown && f.guideSampleSerial && f.guideEpoch && f.guideCounterPixels &&
        f.guideInvalidPixels<=f.guideCounterPixels && f.guideTargetInvalidPixels<=f.guideInvalidPixels &&
        f.guideRepairedPixels<=f.guideTargetInvalidPixels &&
        std::uint64_t(f.guideRepairedPixels)+f.guideRepairFailedPixels<=f.guideTargetInvalidPixels;
}
struct SdkSample
{
    std::uintptr_t context=0;
    std::uint64_t frame=0;
    double atMs=-1;
    int queued=-1,result=0;
    // The exact current receipt has a query result, including errors/warnings.
    // Successful queued-count evidence is separate and may remain unknown (-1).
    bool known=false;
};
class SdkCache
{
    mutable std::mutex mutex;
    SdkSample sample;
public:
    void Publish(SdkSample value)
    {
        if(!value.context || !TimingFinite(value.atMs) || value.atMs<0)return;
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock)return;
        if(!value.known || value.queued<0 || value.queued>6)value.queued=-1;
        sample=value;
    }
    SdkSample Read(std::uintptr_t context,std::uint64_t frame,double now,double minimumObservedAt=0) const
    {
        if(!context || !TimingFinite(now) || !TimingFinite(minimumObservedAt))return {};
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock || sample.context!=context || sample.frame!=frame || sample.atMs<minimumObservedAt ||
            now<sample.atMs || now-sample.atMs>500)return {};
        return sample;
    }
};
inline double WeightedRate(std::uint64_t count,double elapsedMs)
{
    return TimingFinite(elapsedMs) && elapsedMs>0 ? double(count)*1000./elapsedMs : -1.;
}
// CPU elapsed time only. A null target avoids both clock reads.
class CpuSpan
{
    double* target;
    std::chrono::steady_clock::time_point start;
public:
    explicit CpuSpan(double* value):target(value)
    { if(target)start=std::chrono::steady_clock::now(); }
    ~CpuSpan()
    { if(target)*target=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count(); }
    CpuSpan(const CpuSpan&)=delete;
    CpuSpan& operator=(const CpuSpan&)=delete;
};
struct Event
{
    bool triggered=false,complete=false;
    std::uint64_t id=0;
    Trigger reason=Trigger::None;
    double atMs=-1,referenceSourceFps=-1,referenceSdkFps=-1;
    std::array<Frame,Capacity> frames{};
    std::size_t count=0,postCount=0;
};
// Whole-test totals are independent of the bounded live/event tails.
enum class SessionState : unsigned { Idle, Running, Finished, Interrupted };
struct Session
{
    SessionState state=SessionState::Idle;
    std::uint64_t id=0,recordedFrames=0,acceptedPresentFrames=0,visibleKnown=0;
    double startedAt=-1,stoppedAt=-1,firstEntryAt=-1,lastEntryAt=-1,lastReceiptAt=-1;
    bool staleAtFinish=true;
    std::array<std::uint64_t,11> failures{};
    std::array<std::uint64_t,13> guideReasons{};
    std::uint64_t epochChanges=0,interruptions=0,sequenceGaps=0,clockErrors=0,lockMisses=0;
    std::uint64_t fgRequested=0,f5Requested=0,guideKnown=0,guideUnknown=0;
    std::uint64_t invalidMotion=0,invalidMotionAndReset=0,resetKnownGuide=0;
    std::uint64_t guideRecoveryObservations=0,guideRecoveryUnknown=0;
    std::uint64_t guideOriginalInvalidPixels=0,guideTargetInvalidPixels=0,guideRepairedPixels=0;
    std::uint64_t guideUnrepairedPixels=0,guideRepairFailedPixels=0;
    std::uint64_t guideFullyRepairedFrames=0,guideFullyRepairedAndReset=0;
    std::uint64_t xeZero=0,xeSingle=0,xeMultiple=0,xeUnknown=0,xeQueuedTotal=0;
    std::uint64_t sdkResults=0,sdkErrors=0,sdkWarnings=0;
    std::uint64_t anrObservations=0,anrUnknown=0;
    std::uint64_t danielRequested=0,danielEvalSuccess=0,danielEvalError=0,danielEvalUnknown=0;
    std::uint64_t danielGenerated=0,danielGeneratedKnown=0,danielPresented=0,danielPresentedKnown=0;
    double anrMinFps=-1,anrMaxFps=-1,anrLatestFps=-1,anrObservedAt=-1;
    std::uint64_t danielObservations=0,danielUnknown=0;
    double danielMinFps=-1,danielMaxFps=-1,danielLatestFps=-1,danielObservedAt=-1;
    unsigned providerMask=0,fgMask=0,f5Mask=0,nrMask=0;
    unsigned xeRequestedMask=0,xeAcceptedMask=0,xeDynamicMask=0;
    std::uint64_t xeConditionKnown=0,xeConditionUnknown=0;
    std::uint64_t sourceIntervals=0,sourceDelta=0,sourceDropTriggers=0,sdkDropTriggers=0;
    double sourceElapsedMs=0;
};
struct Snapshot
{
    Session session;
    bool enabled=false,stale=true;
    std::array<Frame,Capacity> frames{};
    std::size_t count=0;
    std::uint64_t missed=0;
    double sourceFps=-1,sdkFps=-1;
    Event event;
};
struct Summary
{
    Session session;
    bool enabled=false,available=false,stale=true;
    std::size_t count=0;
    std::uint64_t missed=0;
    double sourceFps=-1,sdkFps=-1;
    struct EventSummary
    {
        bool triggered=false,complete=false;
        std::uint64_t id=0;
        Trigger reason=Trigger::None;
        std::size_t count=0;
    } event;
};
class Recorder
{
    std::atomic<bool> enabled{true};
    std::atomic<std::uint64_t> missed{0};
    mutable std::mutex mutex;
    std::array<Frame,Capacity> ring{};
    std::size_t head=0,count=0,postRemaining=0;
    Event event;
    Session session;
    Frame sessionPrevious{};
    Snapshot frozenSession;
    std::uint64_t nextSession=0;
    std::uint64_t nextEvent=0;
    double epochAt=-1,lastEvaluation=-1,lastTrigger=-1,lastReceiptAt=-1;
    double sourceFps=-1,sdkFps=-1,referenceSource=-1,referenceSdk=-1;
    double sourceLowAt=-1,sdkLowAt=-1;

    const Frame& At(std::size_t n)const{return ring[(head+n)%Capacity];}
    bool Stale(double now)const
    {return !count || !TimingFinite(now) || now<At(count-1).atMs || now-At(count-1).atMs>2000;}
    static bool SameEpoch(const Frame& a,const Frame& b)
    {
        return a.owner==b.owner && a.providerContext==b.providerContext && a.source==b.source &&
            a.generation==b.generation && a.provider==b.provider && a.nrRequested==b.nrRequested &&
            a.fgRequested==b.fgRequested && a.f5==b.f5 &&
            a.xeRequestedInterpolations==b.xeRequestedInterpolations &&
            a.xeAcceptedInterpolations==b.xeAcceptedInterpolations &&
            a.xeDynamicKnown==b.xeDynamicKnown && a.xeDynamicRequested==b.xeDynamicRequested;
    }
    void NewEpoch(double now)
    {
        head=count=0;epochAt=now;lastEvaluation=lastReceiptAt=-1;
        sourceFps=sdkFps=referenceSource=referenceSdk=sourceLowAt=sdkLowAt=-1;
        if(postRemaining){event.complete=true;postRemaining=0;}
    }
    void Freeze(Trigger reason,double now)
    {
        if(postRemaining || (lastTrigger>=0 && now>=lastTrigger && now-lastTrigger<10000))return;
        if(session.state==SessionState::Running && now>=session.startedAt)
        {
            if(reason==Trigger::SourceRateDrop)++session.sourceDropTriggers;
            if(reason==Trigger::SdkRateDrop)++session.sdkDropTriggers;
        }
        event={};event.triggered=true;event.id=++nextEvent;event.reason=reason;event.atMs=now;
        event.referenceSourceFps=referenceSource;event.referenceSdkFps=referenceSdk;
        const auto keep=std::min(count,Capacity-PostFrames);
        for(std::size_t n=0;n<keep;++n)event.frames[n]=At(count-keep+n);
        event.count=keep;postRemaining=PostFrames;lastTrigger=now;
    }
    void Rates(double now,double receiptAt)
    {
        if(lastEvaluation>=0 && now-lastEvaluation<100)return;
        lastEvaluation=now;sourceFps=sdkFps=-1;
        if(count<2)return;
        std::size_t first=count-1;
        while(first>0 && now-At(first).atMs<250)--first;
        const auto intervals=count-first-1;
        const auto span=At(count-1).atMs-At(first).atMs;
        if(!intervals || span<100)return;
        // The source sequence advances before the recorder's try-lock. Retained
        // entries can be sparse without the source itself running any slower.
        sourceFps=WeightedRate(At(count-1).sequence-At(first).sequence,span);
        const auto& latest=At(count-1);
        if(latest.provider==Provider::XeFG)
        {
            bool known=true;std::uint64_t queued=0;
            for(std::size_t n=first+1;n<count;++n)
            {
                const auto& f=At(n);
                known=known && f.sequence-At(n-1).sequence==1 &&
                    f.sdkQueued>=0 && f.sdkQueued<=6 && f.visibleAccepted;
                if(f.sdkQueued>=0 && f.sdkQueued<=6)queued+=static_cast<unsigned>(f.sdkQueued);
            }
            if(known)sdkFps=WeightedRate(queued,span);
        }
        else if((latest.provider==Provider::ANR || latest.provider==Provider::Daniel) && receiptAt>=0 && TimingFinite(latest.sdkFps) && latest.sdkFps>=0 &&
                TimingFinite(latest.sdkObservedAt) && latest.sdkObservedAt>=0 &&
                receiptAt>=latest.sdkObservedAt && receiptAt-latest.sdkObservedAt<=500)
            sdkFps=latest.sdkFps;
        if(now-epochAt<1000)return;
        if(referenceSource<0 && sourceFps>0)referenceSource=sourceFps;
        if(referenceSdk<0 && sdkFps>0)referenceSdk=sdkFps;
        auto observe=[](double value,double& reference,double& lowAt,double observedAt)
        {
            if(value<0 || reference<=0 || observedAt<0){lowAt=-1;return false;}
            if(value<reference*.70)
            {
                if(lowAt<0)lowAt=observedAt;
                return observedAt-lowAt>=300;
            }
            lowAt=-1;
            // A reference adapts gradually while healthy. It never converts
            // unknown observations into zero or instantly follows a collapse.
            reference=reference*.98+value*.02;
            return false;
        };
        const bool sourceDrop=observe(sourceFps,referenceSource,sourceLowAt,now);
        const bool sdkDrop=observe(sdkFps,referenceSdk,sdkLowAt,receiptAt);
        if(sourceDrop)Freeze(Trigger::SourceRateDrop,now);
        else if(sdkDrop && latest.fgRequested)Freeze(Trigger::SdkRateDrop,receiptAt);
    }
    Snapshot ReadLocked(double now) const
    {
        Snapshot out;out.session=session;
        out.session.lockMisses=missed.load(std::memory_order_relaxed);
        out.enabled=Enabled();out.count=count;out.missed=missed.load(std::memory_order_relaxed);
        for(std::size_t n=0;n<count;++n)out.frames[n]=At(n);
        out.event=event;out.stale=Stale(now);
        if(!out.stale){out.sourceFps=sourceFps;out.sdkFps=sdkFps;}
        return out;
    }
    void FinishLocked(double now,SessionState state)
    {
        if(session.state!=SessionState::Running)return;
        session.state=state;
        if(!TimingFinite(now) || now<session.startedAt || now<session.lastReceiptAt)
        {++session.clockErrors;session.stoppedAt=-1;}
        else session.stoppedAt=now;
        session.staleAtFinish=!session.recordedFrames || session.stoppedAt<0 ||
            now<session.lastEntryAt || now-session.lastEntryAt>2000;
        session.lockMisses=missed.load(std::memory_order_relaxed);
        if(postRemaining){postRemaining=0;event.complete=true;}
        frozenSession=ReadLocked(now);
    }
    void ObserveSession(const Frame& f,double receipt)
    {
        if(session.state!=SessionState::Running || f.atMs<session.startedAt || session.startedAt<0)return;
        auto& t=session;
        if(t.recordedFrames)
        {
            if(!SameEpoch(sessionPrevious,f))++t.epochChanges;
            else if(f.atMs-sessionPrevious.atMs>2000)++t.interruptions;
            else
            {
                ++t.sourceIntervals;t.sourceDelta+=f.sequence-sessionPrevious.sequence;
                t.sourceElapsedMs+=f.atMs-sessionPrevious.atMs;
                t.sequenceGaps+=f.sequence-sessionPrevious.sequence-1;
            }
        }
        else t.firstEntryAt=f.atMs;
        ++t.recordedFrames;t.lastEntryAt=f.atMs;
        if(receipt<0)++t.clockErrors;else t.lastReceiptAt=receipt;
        sessionPrevious=f;
        t.acceptedPresentFrames+=f.visibleAccepted;t.visibleKnown+=f.visibleResultKnown;
        const auto stage=static_cast<unsigned>(f.failure);
        if(stage<t.failures.size())++t.failures[stage];
        t.providerMask|=1u<<static_cast<unsigned>(f.provider);
        t.fgMask|=1u<<f.fgRequested;t.f5Mask|=1u<<f.f5;t.nrMask|=1u<<f.nrRequested;
        t.fgRequested+=f.fgRequested;t.f5Requested+=f.f5;
        if(f.f5)
        {
            if(f.guideReason>=0 && f.guideReason<13)
            {
                ++t.guideKnown;++t.guideReasons[f.guideReason];
                t.resetKnownGuide+=f.historyReset;
                if(f.guideReason==5){++t.invalidMotion;t.invalidMotionAndReset+=f.historyReset;}
            }
            else ++t.guideUnknown;
            if(RecoveryKnown(f))
            {
                ++t.guideRecoveryObservations;
                t.guideOriginalInvalidPixels+=f.guideInvalidPixels;
                t.guideTargetInvalidPixels+=f.guideTargetInvalidPixels;
                t.guideRepairedPixels+=f.guideRepairedPixels;
                t.guideUnrepairedPixels+=f.guideInvalidPixels-f.guideRepairedPixels;
                t.guideRepairFailedPixels+=f.guideRepairFailedPixels;
                if(f.guideInvalidPixels && f.guideInvalidPixels==f.guideRepairedPixels)
                {
                    ++t.guideFullyRepairedFrames;
                    t.guideFullyRepairedAndReset+=f.historyReset;
                }
            }
            else ++t.guideRecoveryUnknown;
        }
        if(f.fgRequested && f.provider!=Provider::None)
        {
            if(f.sdkResultKnown){++t.sdkResults;t.sdkErrors+=f.sdkResult<0;t.sdkWarnings+=f.sdkResult>0;}
            if(f.provider==Provider::XeFG)
            {
                const bool conditions=f.xeRequestedInterpolations>=1&&f.xeRequestedInterpolations<=5&&
                    f.xeAcceptedInterpolations>=1&&f.xeAcceptedInterpolations<=5&&f.xeDynamicKnown;
                if(conditions)
                {
                    ++t.xeConditionKnown;
                    t.xeRequestedMask|=1u<<f.xeRequestedInterpolations;
                    t.xeAcceptedMask|=1u<<f.xeAcceptedInterpolations;
                    t.xeDynamicMask|=1u<<f.xeDynamicRequested;
                }
                else ++t.xeConditionUnknown;
                if(receipt<0 || !f.visibleAccepted || !f.sdkResultKnown || f.sdkResult!=0 || f.sdkQueued<0 || f.sdkQueued>6)++t.xeUnknown;
                else {t.xeQueuedTotal+=f.sdkQueued;if(f.sdkQueued==0)++t.xeZero;else if(f.sdkQueued==1)++t.xeSingle;else ++t.xeMultiple;}
            }
            else if(f.provider==Provider::ANR && receipt>=0 && TimingFinite(f.sdkFps) && f.sdkFps>=0 && TimingFinite(f.sdkObservedAt) &&
                    f.sdkObservedAt>=t.startedAt && receipt>=f.sdkObservedAt && receipt-f.sdkObservedAt<=500)
            {
                if(f.sdkObservedAt>t.anrObservedAt)
                {
                    ++t.anrObservations;t.anrObservedAt=f.sdkObservedAt;t.anrLatestFps=f.sdkFps;
                    if(t.anrMinFps<0 || f.sdkFps<t.anrMinFps)t.anrMinFps=f.sdkFps;
                    if(t.anrMaxFps<0 || f.sdkFps>t.anrMaxFps)t.anrMaxFps=f.sdkFps;
                }
                else if(f.sdkObservedAt<t.anrObservedAt)++t.anrUnknown;
            }
            else if(f.provider==Provider::ANR)++t.anrUnknown;
            if(f.provider==Provider::Daniel)
            {
                ++t.danielRequested;
                // Actual cached Streamline rate receipts, kept separate from ANR
                // and never converted into generated/presented frame counts.
                if(receipt>=0 && TimingFinite(f.sdkFps) && f.sdkFps>=0 && TimingFinite(f.sdkObservedAt) &&
                   f.sdkObservedAt>=t.startedAt && receipt>=f.sdkObservedAt && receipt-f.sdkObservedAt<=500)
                {
                    if(f.sdkObservedAt>t.danielObservedAt)
                    {
                        ++t.danielObservations;t.danielObservedAt=f.sdkObservedAt;t.danielLatestFps=f.sdkFps;
                        if(t.danielMinFps<0 || f.sdkFps<t.danielMinFps)t.danielMinFps=f.sdkFps;
                        if(t.danielMaxFps<0 || f.sdkFps>t.danielMaxFps)t.danielMaxFps=f.sdkFps;
                    }
                    else if(f.sdkObservedAt<t.danielObservedAt)++t.danielUnknown;
                }
                else ++t.danielUnknown;
                if(!f.danielEvalKnown)++t.danielEvalUnknown;
                else if(f.danielEvalSucceeded)++t.danielEvalSuccess;
                else ++t.danielEvalError;
                if(f.danielGenerated>=0){++t.danielGeneratedKnown;t.danielGenerated+=f.danielGenerated;}
                if(f.danielPresented>=0){++t.danielPresentedKnown;t.danielPresented+=f.danielPresented;}
            }
        }
    }
public:
    bool Enabled()const{return enabled.load(std::memory_order_relaxed);}
    void StartSession(double now)
    {
        std::lock_guard lock(mutex);
        enabled.store(true,std::memory_order_release);
        NewEpoch(-1);event={};lastTrigger=-1;missed.store(0,std::memory_order_relaxed);
        session={};session.state=SessionState::Running;session.id=++nextSession;
        if(TimingFinite(now) && now>=0)session.startedAt=now;else ++session.clockErrors;
        sessionPrevious={};frozenSession={};
    }
    Snapshot FinishSessionAndRead(double now)
    {
        std::lock_guard lock(mutex);
        FinishLocked(now,SessionState::Finished);
        if(session.state==SessionState::Finished || session.state==SessionState::Interrupted)return frozenSession;
        return ReadLocked(now);
    }
    void SetEnabled(bool value)
    {
        if(Enabled()==value)return;
        std::lock_guard lock(mutex);
        if(enabled.exchange(value,std::memory_order_release)==value)return;
        if(!value)FinishLocked(session.lastReceiptAt>=0?session.lastReceiptAt:session.startedAt,SessionState::Interrupted);
        NewEpoch(-1);event={};lastTrigger=-1;missed.store(0,std::memory_order_relaxed);
    }
    void Observe(Frame frame)
    {
        if(!Enabled() || !frame.owner || !frame.sequence)return;
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock){missed.fetch_add(1,std::memory_order_relaxed);return;}
        if(!Enabled())return;
        if(!TimingFinite(frame.atMs) || frame.atMs<0)
        {if(session.state==SessionState::Running)++session.clockErrors;return;}
        // A Present which entered before Start cannot seed the new test ring,
        // baseline or event either, even if it completes after Start.
        if(session.state==SessionState::Running && frame.atMs<session.startedAt)return;
        if(count && SameEpoch(At(count-1),frame) &&
            (frame.atMs<=At(count-1).atMs || frame.sequence<=At(count-1).sequence))
        {if(session.state==SessionState::Running)++session.clockErrors;return;}
        if(!count || !SameEpoch(At(count-1),frame))NewEpoch(frame.atMs);
        if(count && frame.atMs-At(count-1).atMs>2000)NewEpoch(frame.atMs);
        // Missing XeFG batches have no justified count. Clear low-rate evidence
        // immediately, including between the periodic rate evaluations.
        if(count && frame.provider==Provider::XeFG && frame.sequence-At(count-1).sequence!=1)
            sdkFps=sdkLowAt=-1;
        // The source entry drives host cadence. SDK observations arrive after
        // Present and must be compared with its validated completion clock.
        double receiptAt=frame.atMs+frame.cpuTotalMs;
        if(!TimingFinite(frame.cpuTotalMs) || frame.cpuTotalMs<0 || !TimingFinite(receiptAt) ||
            receiptAt<frame.atMs || (lastReceiptAt>=0 && receiptAt<lastReceiptAt))
        {
            receiptAt=-1;frame.sdkFps=-1;frame.sdkQueued=-1;
            sdkFps=sdkLowAt=-1;
        }
        else lastReceiptAt=receiptAt;
        ObserveSession(frame,receiptAt);
        if(postRemaining)
        {
            if(event.count<Capacity){event.frames[event.count++]=frame;++event.postCount;}
            if(!--postRemaining)event.complete=true;
        }
        if(count==Capacity){head=(head+1)%Capacity;--count;}
        ring[(head+count)%Capacity]=frame;++count;
        Rates(frame.atMs,receiptAt);
        if(frame.failure!=Failure::None)Freeze(Trigger::BridgeFailure,frame.atMs);
    }
    Snapshot Read(double now)const
    {
        std::lock_guard lock(mutex);
        if(session.state==SessionState::Finished || session.state==SessionState::Interrupted)return frozenSession;
        return ReadLocked(now);
    }
    Summary ReadSummary(double now)const
    {
        Summary out;
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock)return out;
        out.session=session;out.session.lockMisses=session.state==SessionState::Running?missed.load(std::memory_order_relaxed):session.lockMisses;
        out.available=true;out.enabled=Enabled();out.count=count;out.missed=missed.load(std::memory_order_relaxed);
        out.event={event.triggered,event.complete,event.id,event.reason,event.count};
        out.stale=Stale(now);
        if(!out.stale){out.sourceFps=sourceFps;out.sdkFps=sdkFps;}
        return out;
    }
};
inline Recorder Published;
inline SdkCache Sdk;
}
