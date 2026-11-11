#include "sdk_context141.hpp"
#include <array>
#include <cstring>
namespace lemmylevni::legacy {
namespace {
// The provider's name as the runtime reports it: SDK 2.4's own DLLs answer the bare "4.1.2", earlier
// loaders prefixed "FSR "; a trailing " *" marks the default provider. Nothing else is 4.1.2.
bool exact(const char* p){
 if(!p)return false;
 if(std::strncmp(p,"FSR ",4)==0)p+=4;
 return std::strcmp(p,"4.1.2")==0||std::strcmp(p,"4.1.2 *")==0;
}
void clear(SdkContextStorage141& s){
 if(s.backend&&s.backend->pNext==&s.version.header)s.backend->pNext=nullptr;
 s.binding={};s.upscale={};s.version={};s.apiVersion={};s.backend=nullptr;s.selectedId=0;s.ready=false;
}
}
ffxReturnCode_t DestroyRetiredContext141(SdkContextStorage141& s,const SdkLifecycleApi141& api){
 if(s.destroyFailed)return FFX_API_RETURN_ERROR;
 if(!s.binding.context){clear(s);return FFX_API_RETURN_OK;}
 if(!api.destroy)return FFX_API_RETURN_ERROR_PARAMETER;
 auto handle=s.binding.context;
 const auto code=api.destroy(&handle,nullptr);
 if(code!=FFX_API_RETURN_OK){s.ready=false;s.destroyFailed=true;return code;}
 clear(s);return code;
}
ContextResult141 CreateContext141(SdkContextStorage141& s,const SdkContextSpec141& spec,
 ffxApiHeader* backend,const SdkLifecycleApi141& api){
 const auto allowed=FFX_UPSCALE_ENABLE_AUTO_EXPOSURE|FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE|
  FFX_UPSCALE_ENABLE_DEPTH_INVERTED|FFX_UPSCALE_ENABLE_DEPTH_INFINITE|
  FFX_UPSCALE_ENABLE_DEBUG_CHECKING|FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE;
 if(s.binding.context||s.destroyFailed||s.backend||!api.create||!api.destroy||!api.query||!api.dispatch||
  !spec.device||!spec.queue||!backend||backend->pNext||
  backend->type!=FFX_API_MAKE_BACKEND_SUB_ID(FFX_API_BACKEND_ID_DX12,0x02)||
  !spec.maxRender.width||!spec.maxRender.height||!spec.display.width||!spec.display.height||
  spec.display.width>16384||spec.display.height>16384||spec.maxRender.width>spec.display.width||
  spec.maxRender.height>spec.display.height||!(spec.flags&FFX_UPSCALE_ENABLE_AUTO_EXPOSURE)||
  (spec.flags&~allowed)||((spec.flags&FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE)&&
                         (spec.flags&FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE)))
  return {ContextStatus141::Invalid,FFX_API_RETURN_ERROR_PARAMETER};
 uint64_t count=0;
 ffxQueryDescGetVersions q{};q.header.type=FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
 q.createDescType=FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;q.device=spec.device;q.outputCount=&count;
 auto code=api.query(nullptr,&q.header);
 if(code!=0)return {ContextStatus141::SdkFailure,code};
 if(!count||count>64)return {ContextStatus141::Unsupported};
 const auto capacity=count;std::array<uint64_t,64> ids{};std::array<const char*,64> names{};
 q.versionIds=ids.data();q.versionNames=names.data();code=api.query(nullptr,&q.header);
 if(code!=0)return {ContextStatus141::SdkFailure,code};
 if(!count||count>capacity)return {ContextStatus141::Unsupported};
 uint64_t selected=0;
 for(uint64_t i=0;i<count;++i)if(ids[i]&&exact(names[i])){selected=ids[i];break;}
 if(!selected)return {ContextStatus141::Unsupported};
 s.selectedId=selected;s.backend=backend;
 s.binding={nullptr,spec.device,spec.queue,spec.maxRender,spec.display,spec.flags,true};
 s.binding.providerId=selected; // RecordUpscale141 holds the live provider to this one
 s.version.header.type=FFX_API_DESC_TYPE_OVERRIDE_VERSION;s.version.versionId=selected;
 s.apiVersion.header.type=FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION;s.apiVersion.header.pNext=nullptr;
 s.apiVersion.version=FFX_UPSCALER_VERSION;s.version.header.pNext=&s.apiVersion.header;
 backend->pNext=&s.version.header;s.upscale.header={FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE,backend};
 s.upscale.flags=spec.flags;s.upscale.maxRenderSize={spec.maxRender.width,spec.maxRender.height};
 s.upscale.maxUpscaleSize={spec.display.width,spec.display.height};
 auto reject=[&](ContextStatus141 status,ffxReturnCode_t error){
  const auto cleanup=DestroyRetiredContext141(s,api);
  return ContextResult141{cleanup==0?status:ContextStatus141::CleanupRequired,cleanup==0?error:cleanup};
 };
 code=api.create(&s.binding.context,&s.upscale.header,nullptr);
 if(code!=0||!s.binding.context)return reject(ContextStatus141::SdkFailure,code?code:ffxReturnCode_t(FFX_API_RETURN_ERROR));
 auto live=s.binding.context;ffxQueryGetProviderVersion p{};p.header.type=FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION;
 code=api.query(&live,&p.header);
 if(code!=0)return reject(ContextStatus141::SdkFailure,code);
 if(live!=s.binding.context||p.versionId!=selected||!exact(p.versionName))return reject(ContextStatus141::Unsupported,0);
 s.ready=true;return {ContextStatus141::Ready};
}
}
