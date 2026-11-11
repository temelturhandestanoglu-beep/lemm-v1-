#include "../OptiScaler/telemetry/MfgTelemetry.h"
#include <cassert>
using namespace Lemmylevni::Telemetry;
unsigned stops=0;
void StopObserver(){++stops;}
int main(){
    Recorder r;r.SetEnabled(true);r.SetContext(4);r.SetDisplayTarget(4,90,100);
    auto a=r.Read(1);assert(a.displayTarget.processId==90&&a.displayTarget.hwnd==100&&a.displayTarget.epoch);
    r.SetDisplayTarget(4,90,100);assert(r.Read(2).displayTarget.epoch==a.displayTarget.epoch);
    r.SetDisplayTarget(7,91,101);assert(r.Read(3).displayTarget.hwnd==100);
    r.SetDisplayTarget(4,90,101);assert(r.Read(4).displayTarget.epoch!=a.displayTarget.epoch);
    a=r.Read(4);r.ResetContext(4);assert(!r.Read(5).displayTarget.hwnd);
    r.SetContext(4);r.SetDisplayTarget(4,90,101);assert(r.Read(6).displayTarget.epoch!=a.displayTarget.epoch);
    r.SetDisplayTarget(4,0,0);assert(!r.Read(7).displayTarget.epoch);
    r.SetDisplayTarget(4,90,101);r.SetEnabled(false);assert(!r.Read(8).displayTarget.hwnd);
    r.SetEnabled(true);assert(!r.Read(9).displayTarget.processId);
    PresentationStopHook.store(StopObserver);
    SetEnabled(true);assert(stops==0);
    SetEnabled(false);assert(stops==1);
    RequestPresentationObserverStop();assert(stops==2);
    PresentationStopHook.store(nullptr);
    SetEnabled(false);assert(stops==2);
}
