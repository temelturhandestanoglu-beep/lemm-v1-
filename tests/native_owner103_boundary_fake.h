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
    // The legacy wrapper declarations use _lifecycleOwner=1. Canonical native
    // identity remains the source; full owner/generation behavior is tested
    // by test_xefg_present_admission104 with the production registry/scopes.
    return OwnerSnapshot{identity,1,1,1,0,false,false};
}
namespace OwnerScopes {
enum class Kind { Present, Maintenance };
struct State { unsigned nativeForward=0;Kind kind=Kind::Present; };
inline State* Find(std::uintptr_t,std::uintptr_t){return nullptr;}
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
// Native debug rendering is outside these provider/queue/OwnedMutex fixtures;
// no debug backbuffer is retained. Actual resize retirement has its own test.
namespace native::motion_debug {
template<class T> bool BeforeNativeResize103(T*){return true;}
}
template<class T> bool RegisterFGLifecycleOwner(T*){return true;}
template<class T> bool IsActiveFGSwapchain(T*){return false;}
