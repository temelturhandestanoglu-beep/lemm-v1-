#pragma once
#include "PresentationObserverController.h"
#include <telemetry/PresentationObserverClient.h>
#include <Util.h>
#include <new>

namespace Lemmylevni::UI
{
using NativePresentationController=PresentationController<Telemetry::Presentation::Client>;
inline std::atomic<NativePresentationController*> NativePresentationInstance{nullptr};
inline void StopNativePresentationObserver()
{
    if(auto* controller=NativePresentationInstance.load(std::memory_order_acquire))controller->RequestStop();
}
inline NativePresentationController* NativeObserver()
{
    // One bounded process-lifetime instance. Its destructor must never wait or
    // close handles concurrently under DllMain. Explicit stop/restart reaps
    // handles on the UI thread; process exit reclaims the final empty instance.
    static auto* instance=[](){
        auto* value=new(std::nothrow) NativePresentationController;
        if(value){
            NativePresentationInstance.store(value,std::memory_order_release);
            Telemetry::PresentationStopHook.store(StopNativePresentationObserver,std::memory_order_release);
        }
        return value;
    }();
    return instance;
}
inline PresentationPanelState ReadNativePresentation(const Telemetry::DisplayTarget& target,bool enabled)
{
    if(auto* controller=NativeObserver())return controller->Read(target,enabled);
    PresentationPanelState failed;
    failed.statusText=Telemetry::Presentation::ClientStatusText(Telemetry::Presentation::ClientStatus::InternalFailure);
    return failed;
}
inline void ApplyNativePresentation(PresentationAction action,const Telemetry::DisplayTarget& target)
{
    auto* controller=NativeObserver();if(!controller)return;
    const auto enabled=[](){return Telemetry::For(Telemetry::Route::Native).Enabled();};
    if(action==PresentationAction::Start && !enabled()){controller->RequestStop();return;}
    try{
        controller->SetExecutable((Util::DllPath().parent_path()/L"LemmylevniPresentationObserver.exe").wstring());
    }catch(...){controller->SetExecutable({});}
    controller->Apply(action,target);
    // A concurrent config disable may signal before Client::Start resets its
    // old stop request. Check again after launching so that case also stops.
    if(!enabled())controller->RequestStop();
}
inline const PresentationPanelHost NativePresentationHost{ReadNativePresentation,ApplyNativePresentation};
} // namespace Lemmylevni::UI
