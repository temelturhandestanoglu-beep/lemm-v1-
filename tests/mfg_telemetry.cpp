#include "../OptiScaler/telemetry/MfgTelemetry.h"
#include <cassert>
#include <cmath>
#include <iostream>
#include <limits>
#include <thread>
using namespace Lemmylevni::Telemetry;
static bool near(double a,double b){return std::abs(a-b)<.001;}
int main(){
    Recorder r;
    r.SetContext(10); r.SetCounts(10,6,6,6);
    auto s=r.Read(0); assert(!s.enabled&&!s.sdkQueuedFps.known);
    r.SetEnabled(true); r.SetContext(10);r.SetCounts(10,6,6,6);
    s=r.Read(0);assert(s.requested==6&&s.accepted==6&&s.capacity==6);
    assert(!s.generatedFrames.known&&!s.displayedFps.known&&!s.appliedMultiplier.known);
    assert(!s.gameFps.known&&!s.sdkQueuedFps.known);
    // 11 real presents span 100 ms; do not count the first batch twice.
    for(int i=0;i<=10;++i)r.Present(10,i*10.,true,true,6,true,true,0);
    s=r.Read(100);assert(near(s.gameFps.value,100)&&near(s.sdkQueuedFps.value,600));
    assert(near(s.sdkQueuedRatio.value,6));assert(s.lastSdkQueued.known&&s.lastSdkQueued.value==6);
    assert(!s.generatedFrames.known&&!s.displayedFps.known&&!s.appliedMultiplier.known&&!s.inputToDisplayMs.known);
    assert(near(s.averageFrameMs.value,10)&&near(s.maximumFrameMs.value,10));
    r.SetCounts(10,6,2,6);s=r.Read(100);assert(s.issue==Issue::MultiplierLimited);
    r.Present(10,110,true,true,0,true,true,0);s=r.Read(110);
    assert(s.issue==Issue::NoFramesQueued&&s.lastSdkQueued.known&&s.lastSdkQueued.value==0);
    r.Present(10,120,true,false,0,true,false,-8);s=r.Read(120);
    assert(s.issue==Issue::StatusUnavailable&&!s.lastSdkQueued.known&&!s.sdkQueuedFps.known);
    r.Present(10,130,false,true,6,true,true,0);s=r.Read(130);
    assert(s.issue==Issue::PresentationFailed&&!s.lastSdkQueued.known);
    r.Present(10,140,true,true,1,false,true,0);s=r.Read(140);assert(s.issue==Issue::GenerationDisabled);
    r.Present(10,150,true,true,1,true,false,-7);s=r.Read(150);assert(s.issue==Issue::SdkRejected);
    r.Present(10,160,true,true,99,true,true,0);s=r.Read(160);assert(s.issue==Issue::InvalidObservation);
    r.SetContext(20);s=r.Read(170);assert(s.accepted==0&&!s.gameFps.known);
    r.Present(10,180,true,true,6,true,true,0);assert(!r.Read(180).lastSdkQueued.known);
    r.Present(20,180,true,true,3,true,true,0);assert(r.Read(180).lastSdkQueued.value==3);
    assert(!r.Read(2400).lastSdkQueued.known&&!r.Read(2400).gameFps.known);
    r.SetMotion(20,Motion::Estimated,2500);r.SetHealth(20,Health::Ready,Health::Unknown);
    s=r.Read(2500);assert(s.motion==Motion::Estimated&&s.xell==Health::Ready&&s.antiLag==Health::Unknown);
    assert(r.Read(5000).motion==Motion::Unknown);
    r.GpuSample(20,Stage::Neural,2.5,5100);s=r.Read(5100);assert(s.neuralMs.known&&s.neuralMs.value==2.5);
    r.GpuSample(20,Stage::Flow,std::numeric_limits<double>::quiet_NaN(),5100);assert(!r.Read(5100).flowMs.known);
    r.SetSourceEpoch(20,1);s=r.Read(5100);assert(s.sourceEpoch==1&&!s.neuralMs.known&&s.motion==Motion::Unknown);
    r.GpuSample(20,Stage::Neural,2.5,5100);r.SetSourceEpoch(20,1);assert(r.Read(5100).neuralMs.known);
    r.SetSourceEpoch(20,2);assert(!r.Read(5100).neuralMs.known&&r.Read(5100).sourceEpoch==2);
    r.SetIssue(20,Issue::MotionInvalid);assert(r.Read(5100).issue==Issue::MotionInvalid);
    r.SetEnabled(false);s=r.Read(5100);assert(!s.enabled&&!s.neuralMs.known&&s.accepted==0);
    r.SetEnabled(true);r.SetContext(30);
    for(int i=0;i<10000;++i)r.Present(30,i,true,true,2,true,true,0);
    s=r.Read(9999);assert(s.sampleCount<=512&&s.sdkQueuedRatio.value==2);
    // Malformed clock observations never poison statistics.
    r.Present(30,-1,true,true,6,true,true,0);
    r.Present(30,std::numeric_limits<double>::infinity(),true,true,6,true,true,0);
    assert(r.Read(9999).lastSdkQueued.value==2);
    r.ResetContext(30);assert(!r.Read(9999).gameFps.known);
    // A new geometry/count/source epoch must not reuse the preceding present
    // window, last SDK count, or a stale SDK error under its new identity.
    Recorder epoch;epoch.SetEnabled(true);epoch.SetContext(77);epoch.SetSourceEpoch(77,1);
    for(int i=0;i<=10;++i)epoch.Present(77,i*10.,true,true,6,true,true,0);
    assert(epoch.Read(100).sdkQueuedFps.known);
    epoch.SetSourceEpoch(77,2);auto fresh=epoch.Read(100);
    assert(fresh.sourceEpoch==2&&!fresh.gameFps.known&&!fresh.sdkQueuedFps.known&&
           !fresh.lastSdkQueued.known&&fresh.sampleCount==0);
    epoch.Present(77,110,true,true,0,true,true,0);fresh=epoch.Read(110);
    assert(fresh.lastSdkQueued.known&&fresh.lastSdkQueued.value==0&&fresh.issue==Issue::NoFramesQueued);
    epoch.SetSourceEpoch(77,3);epoch.Present(77,120,true,false,0,true,false,-8);fresh=epoch.Read(120);
    assert(!fresh.lastSdkQueued.known&&fresh.issue==Issue::StatusUnavailable&&fresh.sdkResult==-8);
    epoch.SetSourceEpoch(77,4);fresh=epoch.Read(120);
    assert(!fresh.lastSdkQueued.known&&fresh.sampleCount==0&&fresh.sdkResult==0);
    std::thread writer([&]{for(int i=0;i<10000;++i){r.SetEnabled(i%2);r.SetContext(40);r.Present(40,i,true,true,2,true,true,0);}});
    for(int i=0;i<10000;++i)(void)r.Read(i);
    writer.join();
    std::cout<<"BAŞARILI: sınırlı telemetri penceresi, kaynak dönemi, sıfır/eksik/hatalı veri ve eşzamanlı kapatma; yalnız CPU\n";
}
