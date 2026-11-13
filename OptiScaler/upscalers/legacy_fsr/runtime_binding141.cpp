#include "pch.h"
#include "runtime_binding141.hpp"
#include <proxies/FfxApi_Proxy.h>
namespace lemmylevni::legacy {
bool RetainRuntimeDx12_141(RuntimeBinding141& out){
 if(out.module)return false;
 FfxModule provider;
 if(!FfxApiProxy::RetainLegacyUpscaleRuntimeDx12(provider))return false;
 out.module=provider.dll;
 out.create=reinterpret_cast<RawSdkProcedure141>(provider.CreateContext);
 out.destroy=reinterpret_cast<RawSdkProcedure141>(provider.DestroyContext);
 out.query=reinterpret_cast<RawSdkProcedure141>(provider.Query);
 out.dispatch=reinterpret_cast<RawSdkProcedure141>(provider.Dispatch);
 out.release=[](void* module){FreeLibrary(static_cast<HMODULE>(module));};
 out.createBytes=sizeof(ffxCreateContextDescUpscale);out.dispatchBytes=sizeof(ffxDispatchDescUpscale);
 out.providerBytes=sizeof(ffxQueryGetProviderVersion);out.versionsBytes=sizeof(ffxQueryDescGetVersions);
 out.backendBytes=sizeof(ffxCreateBackendDX12Desc);
 return true;
}
}
