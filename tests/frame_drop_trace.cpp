#include <telemetry/FrameDropTrace.h>
#include <framegen/dlssg/PresentedRate.h>
#include <cassert>
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
#include <thread>
#include <memory>

using namespace Lemmylevni::Telemetry::FrameDrop;

Frame FrameAt(double at, std::uint64_t sequence, Provider provider=Provider::XeFG)
{
    Frame f; f.owner=1; f.providerContext=2; f.source=3; f.generation=4;
    f.sequence=sequence; f.providerFrame=sequence; f.atMs=at; f.provider=provider;
    f.nrRequested=f.fgRequested=f.f5=true; f.visibleAccepted=true; f.sdkQueued=2;
    f.cpuTotalMs=1.;
    return f;
}

void AnrReceiptClock()
{
    // The SDK query runs after every Present; publication uses 200 ms windows.
    // Source cadence is 10 ms with a 1 ms Present. Entry stamps stay untouched.
    auto recorderStorage=std::make_unique<Recorder>();
    auto& recorder=*recorderStorage;
    PresentedRate provider;
    unsigned queries=0,knownLowEvaluations=0;
    for(unsigned i=0;i<600;++i)
    {
        const double entered=i*10.,completed=entered+1.;
        provider.Observe(completed,[&]() -> std::optional<std::uint32_t> {
            ++queries;return i<300?2u:1u;
        });
        const auto sdk=provider.Sample(completed);
        auto f=FrameAt(entered,i+1,Provider::ANR);
        if(sdk.fps){f.sdkFps=*sdk.fps;f.sdkObservedAt=sdk.atMs;}
        recorder.Observe(f);
        if(i>=300 && i%10==0 && recorder.Read(completed).sdkFps>=0)++knownLowEvaluations;
    }
    const auto result=recorder.Read(5991);
    assert(queries==600); // Recorder reads cannot query the SDK again.
    assert(knownLowEvaluations==30);
    assert(std::abs(result.sourceFps-100)<1e-9 && std::abs(result.sdkFps-100)<1e-9);
    assert(result.event.reason==Trigger::SdkRateDrop && result.event.complete);
    assert(result.frames[result.count-1].atMs==5990);

    // Bad completion clocks cannot establish fresh SDK evidence. The valid
    // source-entry cadence remains separately observable.
    for(const double duration:{-1.,std::numeric_limits<double>::quiet_NaN(),
                              std::numeric_limits<double>::infinity()})
    {
        auto invalidStorage=std::make_unique<Recorder>();
        auto& invalid=*invalidStorage;
        for(unsigned i=0;i<160;++i)
        {
            auto f=FrameAt(i*10.,i+1,Provider::ANR);
            f.cpuTotalMs=duration;f.sdkObservedAt=f.atMs;f.sdkFps=200;
            invalid.Observe(f);
        }
        const auto s=invalid.Read(1600);
        assert(std::abs(s.sourceFps-100)<1e-9 && s.sdkFps<0 && !s.event.triggered);
    }
    auto backwardsStorage=std::make_unique<Recorder>();
    auto& backwards=*backwardsStorage;
    for(unsigned i=0;i<160;++i)
    {
        auto f=FrameAt(i*10.,i+1,Provider::ANR);
        f.cpuTotalMs=i<159?10000.:1.;f.sdkObservedAt=f.atMs+f.cpuTotalMs;f.sdkFps=200;
        backwards.Observe(f);
    }
    assert(backwards.Read(1591).sdkFps<0);
    auto overflowStorage=std::make_unique<Recorder>();
    auto& overflow=*overflowStorage;
    auto excessive=FrameAt(1.e308,1,Provider::ANR);
    excessive.cpuTotalMs=1.e308;excessive.sdkObservedAt=1.e308;excessive.sdkFps=200;
    overflow.Observe(excessive);
    const auto invalid=overflow.Read(1.e308);
    assert(invalid.count==1 && invalid.frames[0].sdkFps<0 && invalid.sdkFps<0);
}

void MissingRecordsAreUnknown()
{
    auto sparseStorage=std::make_unique<Recorder>();
    auto& sparse=*sparseStorage;
    for(unsigned i=0;i<600;++i)
    {
        // Same sequence/time input as the hot path's try-lock misses: the
        // source has presented every 10 ms even when no trace was retained.
        if(i>=300 && i%2)continue;
        sparse.Observe(FrameAt(i*10.,i+1));
        if(i>=310)assert(sparse.Read(i*10.+1).sdkFps<0);
    }
    auto s=sparse.Read(6001);
    assert(std::abs(s.sourceFps-100)<1e-9 && s.sdkFps<0 && !s.event.triggered);
    for(unsigned i=600;i<620;++i)sparse.Observe(FrameAt(i*10.,i+1));
    assert(sparse.Read(6191).sdkFps<0); // The rate window still contains lost batches.
    for(unsigned i=620;i<700;++i)sparse.Observe(FrameAt(i*10.,i+1));
    s=sparse.Read(7001);
    assert(std::abs(s.sourceFps-100)<1e-9 && std::abs(s.sdkFps-200)<1e-9 && !s.event.triggered);

    // A different provider can use its independently timed cached rate; it
    // cannot inherit the XeFG baseline or interpret missing batches as zero.
    for(unsigned i=700;i<860;i+=2)
    {
        auto f=FrameAt(i*10.,i+1,Provider::ANR);
        f.sdkFps=60;f.sdkObservedAt=f.atMs+1.;sparse.Observe(f);
    }
    s=sparse.Read(8601);
    assert(std::abs(s.sourceFps-100)<1e-9 && s.sdkFps==60 && !s.event.triggered);
    for(unsigned i=860;i<1020;i+=2)
    {
        auto f=FrameAt(i*10.,i-859);f.providerContext=77;sparse.Observe(f);
    }
    s=sparse.Read(10201);
    assert(std::abs(s.sourceFps-100)<1e-9 && s.sdkFps<0 && !s.event.triggered);

    auto slowdownStorage=std::make_unique<Recorder>();

    auto& slowdown=*slowdownStorage;
    for(unsigned i=0;i<300;++i)slowdown.Observe(FrameAt(i*10.,i+1));
    for(unsigned i=0;i<120;i+=2)slowdown.Observe(FrameAt(3000+i*20.,301+i));
    s=slowdown.Read(5401);
    assert(std::abs(s.sourceFps-50)<1e-9 && s.sdkFps<0 && s.event.reason==Trigger::SourceRateDrop);

    auto interruptedStorage=std::make_unique<Recorder>();

    auto& interrupted=*interruptedStorage;
    for(unsigned i=0;i<301;++i)
    {
        if(i==245)continue;
        auto f=FrameAt(i*10.,i+1);if(i>=200)f.sdkQueued=1;
        interrupted.Observe(f);
    }
    assert(!interrupted.Read(3001).event.triggered); // Lost batch clears prior sustained-low evidence.
    for(unsigned i=301;i<350;++i)
    {
        auto f=FrameAt(i*10.,i+1);f.sdkQueued=1;interrupted.Observe(f);
    }
    assert(interrupted.Read(3501).event.reason==Trigger::SdkRateDrop);

    auto invalidStorage=std::make_unique<Recorder>();

    auto& invalid=*invalidStorage;
    for(unsigned i=0;i<100;++i)invalid.Observe(FrameAt(i*10.,i+1));
    for(const auto sequence:{100u,99u,0u})
    {
        invalid.Observe(FrameAt(1000,sequence));
        s=invalid.Read(1001);
        assert(s.count==100 && std::abs(s.sourceFps-100)<1e-9 && !s.event.triggered);
    }
    invalid.Observe(FrameAt(1000,0,Provider::ANR));
    assert(invalid.Read(1001).count==100);
    auto changed=FrameAt(1000,1);++changed.generation;invalid.Observe(changed);
    assert(invalid.Read(1001).count==1 && invalid.Read(1001).sourceFps<0);
}

void LightweightSummary()
{
    auto recorderStorage=std::make_unique<Recorder>();
    auto& recorder=*recorderStorage;
    for(unsigned i=0;i<200;++i)recorder.Observe(FrameAt(i*10.,i+1));
    auto bad=FrameAt(2000,201);bad.failure=Failure::Copy;recorder.Observe(bad);
    for(unsigned i=201;i<240;++i)recorder.Observe(FrameAt(i*10.,i+1));
    const auto full=recorder.Read(2401);
    const auto summary=recorder.ReadSummary(2401);
    static_assert(sizeof(summary)<1024); // The UI contract never copies a frame array.
    assert(summary.available && summary.enabled && !summary.stale);
    assert(summary.count==240 && summary.count==full.count && summary.missed==full.missed);
    assert(summary.sourceFps==100 && summary.sdkFps==200);
    assert(summary.sourceFps==full.sourceFps && summary.sdkFps==full.sdkFps);
    assert(summary.event.triggered && summary.event.complete && summary.event.id==full.event.id);
    assert(summary.event.reason==Trigger::BridgeFailure && summary.event.count==full.event.count);
    const auto stale=recorder.ReadSummary(5000);
    assert(stale.available && stale.stale && stale.sourceFps<0 && stale.sdkFps<0);
    assert(stale.event.id==summary.event.id);
    recorder.SetEnabled(false);
    const auto disabled=recorder.ReadSummary(5000);
    assert(!disabled.enabled && disabled.count==0 && disabled.sourceFps<0 && !disabled.event.triggered);
    recorder.SetEnabled(true);
    const auto empty=recorder.ReadSummary(5000);
    assert(empty.available && empty.enabled && empty.stale && empty.count==0 && !empty.event.triggered);
}

int main()
{
    AnrReceiptClock();
    MissingRecordsAreUnknown();
    LightweightSummary();
    auto rStorage=std::make_unique<Recorder>();
    auto& r=*rStorage;
    r.SetEnabled(false);
    r.Observe(FrameAt(0,1));
    assert(!r.Read(0).enabled && r.Read(0).count==0);
    r.SetEnabled(true);
    for(unsigned i=0;i<800;++i) r.Observe(FrameAt(i*10.,i+1));
    auto s=r.Read(8000);
    assert(s.enabled && s.count==512 && s.frames[0].sequence==289 && s.frames[511].sequence==800);
    assert(std::abs(s.sourceFps-100)<1e-9 && std::abs(s.sdkFps-200)<1e-9);
    assert(!s.event.triggered && !s.stale);
    assert(r.Read(11000).stale);

    // A persistent 2 -> 1 SDK output drop with unchanged source cadence is observable.
    for(unsigned i=800;i<900;++i) { auto f=FrameAt(i*10.,i+1); f.sdkQueued=1; r.Observe(f); }
    s=r.Read(9000);
    assert(s.event.triggered && s.event.reason==Trigger::SdkRateDrop && s.event.complete);
    assert(s.event.count<=512 && s.event.count>32 && s.event.frames[s.event.count-1].sdkQueued==1);
    const auto eventId=s.event.id;
    for(unsigned i=900;i<1050;++i) { auto f=FrameAt(i*10.,i+1); f.sdkQueued=1; r.Observe(f); }
    assert(r.Read(10500).event.id==eventId); // No new event/log every low-FPS frame.

    // Provider/source epochs cannot inherit another provider's 200 FPS reference.
    auto switched=FrameAt(10600,1,Provider::ANR); switched.source=90; switched.sdkQueued=-1;
    switched.sdkFps=60; switched.sdkObservedAt=10600; r.Observe(switched);
    s=r.Read(10600);
    assert(s.count==1 && s.sourceFps<0 && s.event.id==eventId);
    assert(s.event.frames[0].provider==Provider::XeFG); // Historical event keeps its own identity.
    for(unsigned i=1;i<160;++i) {auto f=switched; f.sequence=i+1;f.atMs+=i*10.;f.sdkObservedAt=f.atMs;r.Observe(f);}
    assert(r.Read(12200).event.id==eventId);

    auto unknownStorage=std::make_unique<Recorder>();

    auto& unknown=*unknownStorage;
    for(unsigned i=0;i<200;++i){auto f=FrameAt(i*10.,i+1);f.sdkQueued=-1;unknown.Observe(f);}
    s=unknown.Read(2000);
    assert(std::abs(s.sourceFps-100)<1e-9 && s.sdkFps<0 && !s.event.triggered);
    auto invalid=FrameAt(std::numeric_limits<double>::quiet_NaN(),201);
    unknown.Observe(invalid);assert(unknown.Read(2000).count==200);
    invalid.atMs=1800;unknown.Observe(invalid);assert(unknown.Read(2000).count==200);

    auto lossStorage=std::make_unique<Recorder>();

    auto& loss=*lossStorage;
    for(unsigned i=0;i<180;++i)loss.Observe(FrameAt(i*10.,i+1));
    for(unsigned i=0;i<80;++i)loss.Observe(FrameAt(1800+i*20.,181+i));
    s=loss.Read(3400);
    assert(s.event.triggered && s.event.reason==Trigger::SourceRateDrop);
    assert(s.sourceFps>49.9 && s.sourceFps<50.1);

    auto failureStorage=std::make_unique<Recorder>();

    auto& failure=*failureStorage;
    auto bad=FrameAt(10,1);bad.visibleAccepted=false;bad.failure=Failure::Copy;bad.presentResult=-2005270518;
    failure.Observe(bad);s=failure.Read(10);
    assert(s.event.triggered && s.event.reason==Trigger::BridgeFailure && s.event.frames[0].failure==Failure::Copy);
    assert(!s.event.frames[0].visibleAccepted && s.event.frames[0].presentResult==-2005270518);
    failure.SetEnabled(false);assert(failure.Read(20).count==0 && !failure.Read(20).event.triggered);

    // Queue counts are summed over actual elapsed time, never mean(per-frame FPS).
    auto weightedStorage=std::make_unique<Recorder>();
    auto& weighted=*weightedStorage;
    weighted.Observe(FrameAt(0,1));
    auto f=FrameAt(200,2);f.sdkQueued=24;weighted.Observe(f);
    f=FrameAt(400,3);f.sdkQueued=24;weighted.Observe(f);
    f=FrameAt(900,4);f.sdkQueued=30;weighted.Observe(f);
    // Individual XeFG batches above six are corrupt, not manufactured high FPS.
    assert(weighted.Read(900).sdkFps<0);
    assert(std::abs(WeightedRate(78,900)-86.66666666666667)<1e-9);
    assert(WeightedRate(1,0)<0 && WeightedRate(1,std::numeric_limits<double>::infinity())<0);
    auto irregularStorage=std::make_unique<Recorder>();
    auto& irregular=*irregularStorage;
    irregular.Observe(FrameAt(0,1));
    f=FrameAt(60,2);f.sdkQueued=2;irregular.Observe(f);
    f=FrameAt(120,3);f.sdkQueued=2;irregular.Observe(f);
    f=FrameAt(300,4);f.sdkQueued=3;irregular.Observe(f);
    assert(std::abs(irregular.Read(300).sdkFps-23.33333333333333)<1e-9);

    SdkCache sdk;
    sdk.Publish({2,7,100,2,0,true});
    assert(sdk.Read(2,7,100).queued==2);
    assert(sdk.Read(3,7,100).queued<0 && sdk.Read(2,8,100).queued<0);
    assert(sdk.Read(2,7,601).queued<0 && sdk.Read(2,7,90).queued<0);
    // A recycled context/serial cannot lend the previous Present's receipt to a new one.
    assert(sdk.Read(2,7,110,105).queued<0);
    assert(sdk.Read(2,7,110,100).queued==2);
    sdk.Publish({2,8,110,0,0,true});assert(sdk.Read(2,8,110).queued==0);
    sdk.Publish({2,9,120,2,-1,false});assert(sdk.Read(2,9,120).queued<0);
    sdk.Publish({2,10,130,7,0,true});assert(sdk.Read(2,10,130).queued<0);

    auto concurrentStorage=std::make_unique<Recorder>();

    auto& concurrent=*concurrentStorage;
    std::thread writer([&]{for(unsigned i=0;i<10000;++i)concurrent.Observe(FrameAt(i, i+1));});
    for(unsigned i=0;i<300;++i){
        auto view=concurrent.Read(10000);assert(view.count<=512 && view.event.count<=512);
        const auto summary=concurrent.ReadSummary(10000);
        assert(summary.count<=512 && summary.event.count<=512);
        if(!summary.available)assert(summary.stale && summary.sourceFps<0 && summary.sdkFps<0);
    }
    writer.join();
    const auto begin=std::chrono::steady_clock::now();
    auto benchStorage=std::make_unique<Recorder>();
    auto& bench=*benchStorage;
    for(unsigned i=0;i<100000;++i)bench.Observe(FrameAt(i*10.,i+1));
    const auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-begin).count();
    std::cout << "PASS ANR receipt clock/missing-record coverage/summary/ring/disabled/rates/epochs/stale/unknown/source-drop/SDK-drop/failure/cooldown/SDK-cache/concurrency\n";
    std::cout << "CPU-only recorder benchmark, ns/observation: " << ns/100000. << '\n';
}
