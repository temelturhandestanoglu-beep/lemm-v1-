#pragma once
#include "GpuTimingPlan.h"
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
enum class Provider : unsigned { None, ANR, XeFG };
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
    int guideReason=-1;
    std::uint64_t guideAge=0;
    double cpuTotalMs=-1,allocatorWaitMs=-1,sourceWaitMs=-1,copyRecordMs=-1;
    double guideCpuMs=-1,nrCpuMs=-1,nrWaitMs=-1,visiblePresentMs=-1;
    // ANR is a cached output-rate observation; XeFG supplies the count from the
    // exact existing per-Present query. Neither value means displayed FPS.
    double sdkFps=-1,sdkObservedAt=-1;
    int sdkQueued=-1,sdkResult=0;
    bool sdkResultKnown=false;
    std::int64_t presentResult=0,visibleResult=0;
    bool visibleResultKnown=false;
    Failure failure=Failure::None;
};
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
    std::size_t count=0;
};
struct Snapshot
{
    bool enabled=false,stale=true;
    std::array<Frame,Capacity> frames{};
    std::size_t count=0;
    std::uint64_t missed=0;
    double sourceFps=-1,sdkFps=-1;
    Event event;
};
struct Summary
{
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
            a.fgRequested==b.fgRequested && a.f5==b.f5;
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
        else if(latest.provider==Provider::ANR && receiptAt>=0 && TimingFinite(latest.sdkFps) && latest.sdkFps>=0 &&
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
public:
    bool Enabled()const{return enabled.load(std::memory_order_relaxed);}
    void SetEnabled(bool value)
    {
        if(Enabled()==value)return;
        std::lock_guard lock(mutex);
        if(enabled.exchange(value,std::memory_order_release)==value)return;
        NewEpoch(-1);event={};lastTrigger=-1;missed.store(0,std::memory_order_relaxed);
    }
    void Observe(Frame frame)
    {
        if(!Enabled() || !frame.owner || !frame.sequence || !TimingFinite(frame.atMs) || frame.atMs<0)return;
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock){missed.fetch_add(1,std::memory_order_relaxed);return;}
        if(!Enabled())return;
        if(count && SameEpoch(At(count-1),frame) &&
            (frame.atMs<=At(count-1).atMs || frame.sequence<=At(count-1).sequence))return;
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
        if(postRemaining)
        {
            if(event.count<Capacity)event.frames[event.count++]=frame;
            if(!--postRemaining)event.complete=true;
        }
        if(count==Capacity){head=(head+1)%Capacity;--count;}
        ring[(head+count)%Capacity]=frame;++count;
        Rates(frame.atMs,receiptAt);
        if(frame.failure!=Failure::None)Freeze(Trigger::BridgeFailure,frame.atMs);
    }
    Snapshot Read(double now)const
    {
        Snapshot out;
        if(!Enabled())return out;
        std::lock_guard lock(mutex);
        if(!Enabled())return out;
        out.enabled=true;out.count=count;out.missed=missed.load(std::memory_order_relaxed);
        for(std::size_t n=0;n<count;++n)out.frames[n]=At(n);
        out.event=event;
        out.stale=Stale(now);
        if(!out.stale){out.sourceFps=sourceFps;out.sdkFps=sdkFps;}
        return out;
    }
    Summary ReadSummary(double now)const
    {
        Summary out;
        if(!Enabled())return out;
        std::unique_lock lock(mutex,std::try_to_lock);
        if(!lock || !Enabled())return out;
        out.enabled=out.available=true;out.count=count;out.missed=missed.load(std::memory_order_relaxed);
        out.event={event.triggered,event.complete,event.id,event.reason,event.count};
        out.stale=Stale(now);
        if(!out.stale){out.sourceFps=sourceFps;out.sdkFps=sdkFps;}
        return out;
    }
};
inline Recorder Published;
inline SdkCache Sdk;
}
