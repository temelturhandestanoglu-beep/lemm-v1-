#pragma once
// These legacy fixtures isolate provider admission/telemetry. No native owner is
// registered, and lifecycle tracing is an external sink. Actual owner scopes and
// Frame103 publication have separate production-header tests; these stubs are not
// evidence for ownership, GPU completion or physical presentation.
#include "../OptiScaler/framegen/lifecycle/FrameBundle.h"
namespace FrameLifecycle::Dx12 {
template<class T> std::optional<OwnerSnapshot> OwnerOf(T* source){
    (void)source;
#ifdef TEST_WRAPPER_OWNER103
    // Wrapper-only replays opt into the stable owner declared by their fake.
    // No owner/grant behavior is inferred from this external-boundary fixture.
    if(source)return OwnerSnapshot{reinterpret_cast<std::uintptr_t>(source),1,1,1,0,false,false};
#endif
    return {};
}
namespace OwnerScopes {
enum class Kind { Present, SdkTransaction, Maintenance };
struct State { unsigned nativeForward=0;Kind kind=Kind::Present; };
inline State* Find(std::uintptr_t,std::uintptr_t){return nullptr;}
}
struct PresentScope {
    template<class T> PresentScope(T*,std::uintptr_t,PresentRole=PresentRole::Physical){}
    explicit operator bool()const{return true;}
    bool MaintenanceContinuation()const{return false;}
};
struct NativeForwardScope {template<class T> explicit NativeForwardScope(T*,bool=false,PresentRole=PresentRole::Physical){}};
using ResizeForwardScope=NativeForwardScope;
}
// No native debug renderer or retained debug backbuffer exists in these legacy
// fixtures. Its real per-chain completion/resize retirement has a separate test.
namespace native::motion_debug {
template<class T> bool BeforeNativeResize103(T*){return true;}
}
template<class T> bool IsActiveFGSwapchain(T*){return false;}
namespace Lemmylevni::Diagnostics::Frame103 {
struct Call {
    Call(std::uintptr_t,bool,const char*){}
    template<class Result> void Finish(Result){}
};
template<class Queue> void Request(unsigned,Queue*){}
}
