#include <cstdlib>
#include <string_view>
#include "external/streamline/sl_result.h"
template<class... T>void hookLog(T&&...){}
#define LOG_TRACE(...) hookLog(__VA_ARGS__)
std::function<void()> onSkipDebug;int skipDebugCalls=0;
template<class... T>void hookDebug(const char* message,T&&...){
 if(std::string_view(message)=="Skipping the FG tagging of potential DLSS resources"){
  ++skipDebugCalls;if(onSkipDebug)onSkipDebug();
 }
}
#define LOG_DEBUG(...) hookDebug(__VA_ARGS__)
#define LOG_WARN(...) hookLog(__VA_ARGS__)
#define LOG_ERROR(...) hookLog(__VA_ARGS__)
namespace magic_enum{template<class T>const char* enum_name(T){return "";}}
using BufferType=sl::BufferType;
constexpr uint32_t D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=1,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=2,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=4;
enum class RRTagSource{SetTag};
Sl_Inputs* activeInput=nullptr;std::function<void()> betweenItems,onOriginal;int probes=0,rrProbes=0,originals=0;
void probeSLResourceTag(const sl::ResourceTag&,uint32_t,uint32_t,RRTagSource){if(++probes==2&&betweenItems)betweenItems();}
void probeRRResourceTag(const sl::ResourceTag&,uint32_t,uint32_t,RRTagSource){++rrProbes;}
sl::RenderAPI renderApi=sl::RenderAPI::eD3D12;
sl::Result o_slSetTag(const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*){++originals;if(onOriginal)onOriginal();return sl::Result::eErrorFeatureMissing;}
struct StreamlineHooks{static sl::Result hkslSetTag(const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*);};
PRODUCTION_GLOBAL_HOOK
int main(int argc,char** argv){
 assert(argc==2);const int test=std::atoi(argv[1]);
 XeFG_Dx12 fg;Swap chain;State::Instance().currentFG=&fg;State::Instance().currentFGSwapchain=&chain;
 ID3D12Resource depth,motion,hud;motion.desc.Format=DXGI_FORMAT_R16G16_FLOAT;hud.desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;hud.desc.Width=1920;hud.desc.Height=1080;
 sl::Resource d{},m{},h{};d.native=&depth;m.native=&motion;h.native=&hud;
 sl::ResourceTag td{},tm{},th{};td.type=sl::kBufferTypeDepth;td.resource=&d;tm.type=sl::kBufferTypeMotionVectors;tm.resource=&m;th.type=sl::kBufferTypeHUDLessColor;th.resource=&h;
 td.lifecycle=tm.lifecycle=th.lifecycle=sl::eValidUntilPresent;td.extent=tm.extent={0,0,1600,900};th.extent={0,0,1920,1080};
 auto constants=[] {sl::Constants c;c.depthInverted=c.motionVectorsJittered=c.motionVectorsDilated=c.orthographicProjection=c.reset=sl::Boolean::eFalse;c.mvecScale={1,1};c.jitterOffset={0,0};c.cameraNear=0.1f;c.cameraFar=1000;c.cameraFOV=1;c.cameraAspectRatio=1.777f;return c;};
 auto present=[&](Sl_Inputs& input){input.modernMarkPresent(100);fg.Mutex.lock(2);bool ok=input.modernPresent(&fg);fg.Mutex.unlockThis(2);return ok;};
 auto reset=[&]{fg.serial=0;fg.starts=fg.presents=0;fg.tagged.clear();fg.highWatermark=0;fg.bound.reset();probes=rrProbes=originals=0;State::Instance().gameQuirks.skip=false;betweenItems={};onOriginal={};onSkipDebug={};skipDebugCalls=0;*Config::Instance()=Config{};d.state=0;td.lifecycle=tm.lifecycle=th.lifecycle=sl::eValidUntilPresent;};
 if(test==1||test==0){
  Sl_Inputs input;activeInput=&input;sl::ResourceTag batch[]={td,tm};
  betweenItems=[&]{assert(input.legacyResources==1);assert(!input.modernConstants(constants(),100,0)&&"exact promotion must wait between global batch items");assert(!input.modernResource(td,nullptr,100,0));};
  onOriginal=[&]{assert(input.legacyResources==2);assert(!input.modernConstants(constants(),100,0)&&"lease survives original SL forwarding/reentry");};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(0),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);
  assert(originals==1&&probes==2&&input.legacyResources==2&&fg.starts==0&&fg.tagged.empty());
  betweenItems={};onOriginal={};assert(input.modernConstants(constants(),100,0));assert(input.modernResource(td,nullptr,100,0));assert(!present(input)&&"old batch motion must not become exact source motion");
  assert(input.modernConstants(constants(),102,0));assert(input.modernResource(td,nullptr,102,0));assert(input.modernResource(tm,nullptr,102,0));input.modernMarkPresent(102);fg.Mutex.lock(2);assert(input.modernPresent(&fg));fg.Mutex.unlockThis(2);
  // A modern batch pins its initial candidate too, even if an outer Present retires it between items.
  reset();Sl_Inputs modern;activeInput=&modern;assert(modern.modernConstants(constants(),100,0));
  betweenItems=[&]{assert(!present(modern));assert(modern.modernConstants(constants(),102,0));assert(modern.modernResource(td,nullptr,102,0));};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(0),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);betweenItems={};assert(originals==1);
  modern.modernMarkPresent(102);fg.Mutex.lock(2);assert(!modern.modernPresent(&fg)&&"modern batch must not recapture a newer global candidate");fg.Mutex.unlockThis(2);
  reset();Sl_Inputs contended;assert(contended.modernConstants(constants(),100,0));auto oldBatch=contended.beginGlobalTags(0);
  assert(!present(contended));assert(contended.modernConstants(constants(),102,0));fg.Mutex.lock(2);
  assert(!contended.modernResource(tm,nullptr,std::nullopt,0,oldBatch));fg.Mutex.unlockThis(2);
  assert(!contended._modern->table.Current()->poisoned&&"stale batch contention must not poison the newer candidate");
 }
 if(test==2||test==0){
  for(int variant=0;variant<7;++variant){reset();Sl_Inputs input;ID3D12GraphicsCommandList a,b;auto aid=reinterpret_cast<uintptr_t>(&a),bid=reinterpret_cast<uintptr_t>(&b);slxefg::Recordings().Open(aid);slxefg::Recordings().Open(bid);
   td.lifecycle=tm.lifecycle=sl::eOnlyValidNow;assert(input.modernResource(td,&a,100,0));assert(input.modernResource(tm,&a,100,0));assert(input.modernConstants(constants(),100,0));
   const auto old=input._modern->table.Current()->resources[0];void* list=&a;auto repeated=td;
   if(variant==0)d.state=17;
   if(variant==1)list=&b;
   if(variant==2)slxefg::Recordings().Open(aid);
   if(variant==3){repeated.lifecycle=sl::eValidUntilPresent;list=nullptr;}
   if(variant==4)list=nullptr;
   if(variant==5)repeated.lifecycle=sl::eValidUntilEvaluate;
   if(variant==6)repeated.lifecycle=sl::eValidUntilPresent;
   assert(!input.modernResource(repeated,list,100,0));assert(!input._modern->table.Current()->poisoned&&"mandatory duplicate declaration variants must not poison");
   const auto now=input._modern->table.Current()->resources[0];assert(now.identity==old.identity&&now.rect==old.rect&&now.state==old.state&&now.presentLifetime==old.presentLifetime&&now.recording==old.recording&&now.sdkTagged==old.sdkTagged);assert(fg.tagged.size()==2);
   if(variant==1){slxefg::Recordings().Close(bid);auto batch=slxefg::Recordings().Before(21,{bid});slxefg::Recordings().After(batch);}
   else {slxefg::Recordings().Close(aid);auto batch=slxefg::Recordings().Before(21,{aid});slxefg::Recordings().After(batch);}
   assert(present(input)==(variant!=1&&variant!=2)&&"duplicate cannot refresh old recording/submission proof");slxefg::Recordings().Release(aid);slxefg::Recordings().Release(bid);
  }
  for(int incompatible=0;incompatible<3;++incompatible){reset();Sl_Inputs input;ID3D12GraphicsCommandList a;auto aid=reinterpret_cast<uintptr_t>(&a);slxefg::Recordings().Open(aid);td.lifecycle=sl::eOnlyValidNow;assert(input.modernResource(td,&a,100,0));auto replacement=td;sl::Resource other=d;ID3D12Resource different;
   if(incompatible==0){other.native=&different;replacement.resource=&other;}if(incompatible==1)++replacement.extent.left;if(incompatible==2)replacement.resource=nullptr;
   assert(!input.modernResource(replacement,&a,100,0));assert(input._modern->table.Current()->poisoned);assert(fg.tagged.size()==1);slxefg::Recordings().Release(aid);
  }
  reset();Sl_Inputs optional;ID3D12GraphicsCommandList a;auto aid=reinterpret_cast<uintptr_t>(&a);slxefg::Recordings().Open(aid);th.lifecycle=sl::eOnlyValidNow;assert(optional.modernResource(th,&a,100,0));h.state=17;assert(!optional.modernResource(th,&a,100,0));assert(optional._modern->table.Current()->poisoned);assert(fg.tagged.size()==1);slxefg::Recordings().Release(aid);
 }
 if(test==3||test==0){
  for(bool mutex:{false,true})for(auto life:{sl::eOnlyValidNow,sl::eValidUntilEvaluate,sl::eValidUntilPresent})for(bool hasList:{false,true}){reset();Sl_Inputs input;activeInput=&input;Config::Instance()->FGUseMutexForSwapchain.value=mutex;ID3D12GraphicsCommandList list;
   td.lifecycle=tm.lifecycle=life;sl::ResourceTag batch[]={td,tm};assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(0),batch,2,hasList?&list:nullptr)==sl::Result::eErrorFeatureMissing);
   assert(originals==1&&probes==2);const bool legal=hasList||life==sl::eValidUntilPresent;assert(input.legacyResources==(legal?2:0)&&"scoped legacy must not extend volatile null-list lifetime");assert(fg.starts==0&&fg.tagged.empty());
  }
 }
 if(test==4||test==0){
  for(uint32_t viewport:{0u,1u}){
   reset();Sl_Inputs input;activeInput=&input;assert(input.modernConstants(constants(),100,0));assert(input.modernResource(td,nullptr,100,0));assert(input.modernResource(tm,nullptr,100,0));
   const auto key=input._modern->table.Current()->key;State::Instance().gameQuirks.skip=true;sl::ResourceTag batch[]={td,tm};
   assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(viewport),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);
   assert(originals==1&&probes==2&&rrProbes==2&&input.legacyResources==0);
   assert(input._modern->table.Matches(key)&&"quirk-skipped foreign viewport must not change FG metadata");assert(present(input));
   State::Instance().gameQuirks.skip=false;assert(input.modernConstants(constants(),102,0));assert(input.modernResource(td,nullptr,102,0));assert(input.modernResource(tm,nullptr,102,0));input.modernMarkPresent(102);fg.Mutex.lock(2);assert(input.modernPresent(&fg));fg.Mutex.unlockThis(2);
  }
  // Actual FG input from another implicit viewport must still latch ambiguity.
  reset();Sl_Inputs foreign;activeInput=&foreign;assert(foreign.modernConstants(constants(),100,0));assert(foreign.modernResource(td,nullptr,100,0));assert(foreign.modernResource(tm,nullptr,100,0));const auto key=foreign._modern->table.Current()->key;sl::ResourceTag batch[]={td,tm};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(1),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);assert(originals==1&&probes==2&&rrProbes==2);assert(!foreign._modern->table.Matches(key));assert(!present(foreign));assert(!foreign.modernConstants(constants(),102,0));
  // Skipped legacy calls still own the full-call lease across original SL reentry.
  reset();Sl_Inputs legacy;activeInput=&legacy;State::Instance().gameQuirks.skip=true;
  onOriginal=[&]{assert(!legacy.modernConstants(constants(),100,0));assert(legacy._modern->route.HasExact());};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(1),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);assert(originals==1&&probes==2&&rrProbes==2&&legacy.legacyResources==0&&fg.starts==0);onOriginal={};assert(legacy.modernConstants(constants(),100,0));
 }
 if(test==5||test==0){
  reset();Sl_Inputs input;activeInput=&input;sl::ResourceTag batch[]={td,tm};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(0),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);
  assert(input.legacyResources==2);probes=rrProbes=originals=0;State::Instance().gameQuirks.skip=true;
  unsigned legacyDuringLog=0,legacyDuringOriginal=0;bool promotedDuringLog=false,promotedDuringOriginal=false;
  onSkipDebug=[&]{legacyDuringLog=input._modern->legacyInFlight;promotedDuringLog=input.modernConstants(constants(),100,0);assert(input._modern->route.HasExact());};
  onOriginal=[&]{legacyDuringOriginal=input._modern->legacyInFlight;promotedDuringOriginal=input.modernConstants(constants(),100,0);};
  assert(StreamlineHooks::hkslSetTag(sl::ViewportHandle(1),batch,2,nullptr)==sl::Result::eErrorFeatureMissing);
  std::cout<<"skip-debug-reentry: legacy_during_log="<<legacyDuringLog<<" exact_promoted_in_log="<<promotedDuringLog<<" legacy_during_original="<<legacyDuringOriginal<<std::endl;
  assert(legacyDuringLog==1&&!promotedDuringLog&&legacyDuringOriginal==1&&!promotedDuringOriginal&&"skip debug callback must remain inside the full-call legacy promotion barrier");
  assert(skipDebugCalls==1&&originals==1&&probes==2&&rrProbes==2&&input.legacyResources==2&&fg.starts==0&&input._modern->legacyInFlight==0);
  onSkipDebug={};onOriginal={};assert(input.modernConstants(constants(),100,0));assert(input.modernResource(td,nullptr,100,0));assert(input.modernResource(tm,nullptr,100,0));assert(present(input));
 }
 if(test==5)std::cout<<"PASS fix3 F2 skip-debug callback and original reentry defer promotion through the whole call\n";
 else if(test==4)std::cout<<"PASS fix2 F1 skipped batch metadata neutrality, probes, original reentry and non-skipped ambiguity\n";
 else if(test)std::cout<<"PASS fix1 I"<<test<<" actual hook/adapter boundary\n";
 else std::cout<<"PASS fix1 I1-I3, fix2 F1 and fix3 F2 batch lease, mandatory stability, legacy lifetime, skipped metadata and log reentry\n";
}
