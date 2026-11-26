#pragma once
// These older fixtures isolate provider/queue/OwnedMutex behavior and model
// native owner admission at the boundary. Full owner scopes and concurrency
// execute from the production header in test_native_owner103.py.
#include "../OptiScaler/framegen/lifecycle/FrameBundle.h"
namespace FrameLifecycle::Dx12
{
template<class T> std::optional<OwnerSnapshot> OwnerOf(T* source)
{
    if(!source)return {};
    const auto identity=reinterpret_cast<std::uintptr_t>(source);
    return OwnerSnapshot{identity,identity,1,1,0,false,false};
}
struct PresentScope
{
    template<class T> PresentScope(T*,std::uintptr_t){}
    explicit operator bool()const{return true;}
    bool MaintenanceContinuation()const{return false;}
};
struct MaintenanceScope
{
    template<class T> MaintenanceScope(T*,std::uintptr_t,bool=false){}
    explicit operator bool()const{return true;}
    bool Renew(){return true;}
};
struct NativeForwardScope{template<class T>explicit NativeForwardScope(T*,bool=false){}};
struct ResizeForwardScope{template<class T>explicit ResizeForwardScope(T*){}};
}
template<class T> bool RegisterFGLifecycleOwner(T*){return true;}
template<class T> bool IsActiveFGSwapchain(T*){return false;}
