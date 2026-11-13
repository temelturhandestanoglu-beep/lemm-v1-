#include "upscalers/legacy_fsr/sdk_context141.hpp"
#include <iostream>
#include <stdexcept>
#include <functional>
#include <vector>
using namespace lemmylevni::legacy;
namespace {
void require(bool b,const char* s){if(!b)throw std::runtime_error(s);}
void* ptr(unsigned n){return reinterpret_cast<void*>(static_cast<uintptr_t>(n));}
std::vector<const char*> names;std::vector<uint64_t> ids;
unsigned creates,destroys;bool createFail,partial,destroyFail,wrongLive,growing;
const ffxCreateContextDescUpscale* saved;
const ffxApiHeader* descriptor(const ffxApiHeader* h,uint64_t type){
 for(unsigned n=0;h&&n<8;++n,h=h->pNext)if(h->type==type)return h;
 return nullptr;
}
const char* liveName="FSR 4.1.2";
ffxReturnCode_t query(ffxContext* c,ffxQueryDescHeader* h){
 if(c){auto* q=reinterpret_cast<ffxQueryGetProviderVersion*>(h);const auto* override=descriptor(&saved->header,FFX_API_DESC_TYPE_OVERRIDE_VERSION);q->versionId=wrongLive?999:override?reinterpret_cast<const ffxOverrideVersion*>(override)->versionId:0;q->versionName=liveName;return 0;}
 auto* q=reinterpret_cast<ffxQueryDescGetVersions*>(h);require(q->device==ptr(10),"query real device");require(q->createDescType==FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE,"SR only");
 if(!q->versionIds){*q->outputCount=names.size();return 0;}
 const auto cap=*q->outputCount;for(size_t i=0;i<names.size()&&i<cap;++i){q->versionIds[i]=ids[i];q->versionNames[i]=names[i];}
 *q->outputCount=growing?cap+1:names.size();return 0;
}
ffxReturnCode_t create(ffxContext* c,ffxCreateContextDescHeader* h,const ffxAllocationCallbacks*){
 ++creates;saved=reinterpret_cast<ffxCreateContextDescUpscale*>(h);if(!createFail||partial)*c=ptr(42);return createFail?FFX_API_RETURN_ERROR:0;
}
ffxReturnCode_t destroy(ffxContext* c,const ffxAllocationCallbacks*){++destroys;if(destroyFail)return FFX_API_RETURN_ERROR;*c=nullptr;return 0;}
ffxReturnCode_t dispatch(ffxContext*,const ffxDispatchDescHeader*){return 0;}
struct F {
 SdkContextStorage141 s;ffxApiHeader backend{2,nullptr};SdkLifecycleApi141 api{create,destroy,query,dispatch};
 SdkContextSpec141 spec{ptr(10),ptr(20),{1280,720},{1920,1080},FFX_UPSCALE_ENABLE_AUTO_EXPOSURE};
 F(){names={"FSR 3.1.5","FSR 4.1.2"};ids={11,22};creates=destroys=0;createFail=partial=destroyFail=wrongLive=growing=false;saved=nullptr;liveName="FSR 4.1.2";}
 ContextResult141 open(){return CreateContext141(s,spec,&backend,api);}
 ~F(){destroyFail=false;if(s.binding.context)DestroyRetiredContext141(s,api);}
};
}
int main(){int pass=0,fail=0;auto test=[&](const char* n,const std::function<void()>& f){try{f();++pass;std::cout<<"PASS "<<n<<'\n';}catch(const std::exception& e){++fail;std::cout<<"FAIL "<<n<<": "<<e.what()<<'\n';}};
 test("SDK 2.4 creation identifies the 4.1.2 header API version",[]{F f;require(f.open().status==ContextStatus141::Ready,"ready");const auto* h=descriptor(&saved->header,FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION);require(h!=nullptr,"missing required API version descriptor");require(reinterpret_cast<const ffxCreateContextDescUpscaleVersion*>(h)->version==FFX_UPSCALER_VERSION,"compiled API version");require(descriptor(&saved->header,FFX_API_DESC_TYPE_OVERRIDE_VERSION)!=nullptr,"provider override retained");});
 test("official bare provider version names select the exact queried provider",[]{for(const auto* name:{"4.1.2","4.1.2 *"}){F f;names={"4.1.1",name,"4.1.20"};ids={11,22,33};liveName=name;require(f.open().status==ContextStatus141::Ready&&f.s.selectedId==22,"bare exact provider");}});
 test("bare lookalike and changed live provider names are rejected",[]{for(const auto* name:{"4.1.20","4.1.2 unofficial","4.1.1","4.1.2*"," 4.1.2"}){F f;names={name};ids={22};require(f.open().status==ContextStatus141::Unsupported&&creates==0,"bare lookalike");}F f;liveName="4.1.1";require(f.open().status==ContextStatus141::Unsupported&&destroys==1&&!f.s.ready,"changed live name");});
 test("exact provider id from runtime and persistent descriptor chain",[]{F f;require(f.open().status==ContextStatus141::Ready,"ready");require(creates==1&&f.s.selectedId==22,"actual id");require(saved==&f.s.upscale&&saved->header.pNext==&f.backend&&f.backend.pNext==&f.s.version.header,"owned chain");require(saved->maxRenderSize.width==1280&&saved->maxUpscaleSize.width==1920&&f.s.binding.forceReset,"actual config");require(DestroyRetiredContext141(f.s,f.api)==0&&!f.s.binding.context&&!f.backend.pNext,"destroy clears chain");});
 test("old and lookalike versions cannot substitute",[]{for(const auto* name:{"FSR 4.1.1","FSR 4.1.20","FSR 4.1.2 unofficial","FSR 3.1.5"}){F f;names={name};ids={5};require(f.open().status==ContextStatus141::Unsupported&&creates==0,"no create");}});
 test("zero or excessive provider counts rejected",[]{F f;names.clear();ids.clear();require(f.open().status==ContextStatus141::Unsupported,"empty");names.resize(65,"FSR 4.1.2");ids.resize(65,1);require(f.open().status==ContextStatus141::Unsupported&&creates==0,"bounded");});
 test("provider list growth cannot overrun selection",[]{F f;growing=true;require(f.open().status==ContextStatus141::Unsupported&&creates==0,"changed count");});
 test("invalid dimensions flags pointers rejected before SDK",[]{F f;f.spec.maxRender.width=1921;require(f.open().status==ContextStatus141::Invalid,"size");f.spec.maxRender={1280,720};f.spec.flags|=FFX_UPSCALE_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS;require(f.open().status==ContextStatus141::Invalid,"flags");f.spec.flags=FFX_UPSCALE_ENABLE_AUTO_EXPOSURE;f.api.query=nullptr;require(f.open().status==ContextStatus141::Invalid&&creates==0,"api");});
 test("existing context and foreign chain never overwritten",[]{F f;require(f.open().status==ContextStatus141::Ready,"ready");require(f.open().status==ContextStatus141::Invalid&&creates==1,"no overwrite");DestroyRetiredContext141(f.s,f.api);f.backend.pNext=&f.backend;require(f.open().status==ContextStatus141::Invalid,"chain");f.backend.pNext=nullptr;});
 test("create error with partial handle is destroyed",[]{F f;createFail=partial=true;require(f.open().status==ContextStatus141::SdkFailure&&destroys==1&&!f.s.binding.context,"partial cleanup");});
 test("live provider mismatch rejected and destroyed",[]{F f;wrongLive=true;require(f.open().status==ContextStatus141::Unsupported&&destroys==1&&!f.s.binding.context,"verified live id");});
 test("destroy failure keeps context and descriptor ownership",[]{F f;require(f.open().status==ContextStatus141::Ready,"ready");destroyFail=true;require(DestroyRetiredContext141(f.s,f.api)!=0&&f.s.binding.context&&f.backend.pNext==&f.s.version.header,"retain on failure");});
 test("cleanup failure cannot publish rejected context",[]{F f;wrongLive=destroyFail=true;require(f.open().status==ContextStatus141::CleanupRequired&&f.s.binding.context&&!f.s.ready,"quarantine");});
 test("missing context after successful create rejected",[]{F f;auto nullCreate=[](ffxContext*,ffxCreateContextDescHeader*,const ffxAllocationCallbacks*)->ffxReturnCode_t{return 0;};f.api.create=nullCreate;require(f.open().status==ContextStatus141::SdkFailure&&!f.s.ready,"null context");});
 std::cout<<pass<<" passed, "<<fail<<" failed\n";return fail?1:0;
}
