#pragma once
#include "sdk_dispatch141.hpp"
namespace lemmylevni::legacy {
struct SdkLifecycleApi141 {
 PfnFfxCreateContext create=nullptr;PfnFfxDestroyContext destroy=nullptr;
 PfnFfxQuery query=nullptr;PfnFfxDispatch dispatch=nullptr;
};
struct SdkContextSpec141 {void* device=nullptr;void* queue=nullptr;Size maxRender{},display{};uint32_t flags=0;};
enum class ContextStatus141 {Ready,Invalid,Unsupported,SdkFailure,CleanupRequired};
struct ContextResult141 {ContextStatus141 status;ffxReturnCode_t code=0;};
// Stable-address storage. Both this object and the caller-owned backend header
// chain must remain alive until successful destruction. Not a GPU lifetime owner.
struct SdkContextStorage141 {
 SdkContext141 binding{};ffxCreateContextDescUpscale upscale{};ffxOverrideVersion version{};
 // SDK 2.4: the API version this was compiled against (FFX_UPSCALER_VERSION), last in the chain
 // upscale -> backend -> version (provider override) -> apiVersion.
 ffxCreateContextDescUpscaleVersion apiVersion{};
 ffxApiHeader* backend=nullptr;uint64_t selectedId=0;bool ready=false,destroyFailed=false;
 SdkContextStorage141()=default;
 SdkContextStorage141(const SdkContextStorage141&)=delete;
 SdkContextStorage141& operator=(const SdkContextStorage141&)=delete;
};
ContextResult141 CreateContext141(SdkContextStorage141&,const SdkContextSpec141&,ffxApiHeader*,const SdkLifecycleApi141&);
// Call only after all recordings are submitted/discarded AND GPU use has ended.
// Failed destruction retains storage and must not be retried or unloaded.
ffxReturnCode_t DestroyRetiredContext141(SdkContextStorage141&,const SdkLifecycleApi141&);
}
