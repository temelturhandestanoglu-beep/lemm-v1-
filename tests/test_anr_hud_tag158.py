"""Replay D3D12 HUD declarations through production SetResource to the Streamline SDK boundary."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
text=(root/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp').read_text()
start=text.index('bool DLSSG_Dx12::SetResource(')
body=text[start:text.index('\n}',start)+2]
fixture=r"""
#include <array>
#include <atomic>
#include "OptiScaler/framegen/dlssg/GuideFormatState.h"
#include "OptiScaler/framegen/StreamlineInputGeneration.h"
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <optional>
#include <mutex>
#include <shared_mutex>
#include <vector>
#include "external/streamline/sl_core_types.h"
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define BUFFER_COUNT 4
using UINT=unsigned;using UINT64=uint64_t;
using DXGI_FORMAT=int;constexpr int DXGI_FORMAT_UNKNOWN=0,D3D12_RESOURCE_STATE_COPY_DEST=4;
enum class FGInput {Upscaler, DLSSG};
enum class FG_ResourceType{Depth,Velocity,UIColor,HudlessColor,Distortion};
enum class FG_ResourceValidity{UntilPresent,ValidNow,UntilPresentFromDispatch,ValidButMakeCopy};
struct Opt{bool v=false;bool value_or_default()const{return v;}};
struct Config{Opt FGDisableHudless,FGOnlyAcceptFirstHudless,FGDisableUI,FGDrawUIOverFG,FGResourceFlip,FGUIPremultipliedAlpha;
 static Config* Instance(){static Config c;return &c;}};
struct State{void* currentFG=nullptr;void* currentFGSwapchain=nullptr;FGInput activeFgInput=FGInput::DLSSG;bool fgHudlessCompare=false,fgChanged=false;
 static State& Instance(){static State s;return s;}};
struct ID3D12Resource{struct Desc{int Format=1;}; Desc GetDesc(){return {};}void SetName(const wchar_t*){}};
struct Dx12Resource{std::optional<uint32_t> streamlineDepthType;FG_ResourceType type{};int frameIndex=-1;unsigned state=0;FG_ResourceValidity validity{};
 ID3D12Resource *resource=nullptr,*copy=nullptr;unsigned top=0,left=0,width=0,height=0;void* cmdList=nullptr;
 ID3D12Resource* GetResource(){return copy?copy:resource;}
 void RecordCopyReceipt(void*,std::uint64_t){}};
namespace std{inline wstring format(const wchar_t*,int,unsigned){return L"copy";}}
struct Sent{unsigned token;sl::BufferType type;void* resource;unsigned state;sl::ResourceLifecycle lifetime;sl::Extent extent;};
struct TestToken : sl::FrameToken{unsigned id{};operator uint32_t() const override{return id;}};
std::vector<Sent> sent;TestToken tokens[4];void (*onToken)()=nullptr;
struct StreamlineProxy{
 static auto GetNewFrameToken(){return [](sl::FrameToken*& out,unsigned* id){
 auto& token=tokens[*id%4];token.id=*id;out=&token;
 if(onToken){auto callback=onToken;onToken=nullptr;callback();}return sl::Result::eOk;};}
 static auto SetTagForFrame(){return [](unsigned frame,unsigned,sl::ResourceTag* t,unsigned,void*){
 sent.push_back({frame,t->type,t->resource->native,t->resource->state,t->lifecycle,t->extent});return sl::Result::eOk;};}
};
struct OwnedMutex {std::atomic_flag busy{};};
struct OwnedTryLockGuard {
 OwnedMutex& mutex;bool owns;
 OwnedTryLockGuard(OwnedMutex& m,int):mutex(m),owns(!m.busy.test_and_set()){}
 ~OwnedTryLockGuard(){if(owns)mutex.busy.clear();}
 explicit operator bool() const{return owns;}
};
// This fixture owns the real guide/frame/format bodies. Native recording and
// private input consumers are separate explicit boundaries, whose real registry
// and adapters are covered by test_ifg_copy_consumers103.py.
struct DLSSGInputUses103 {
 using Use=std::shared_ptr<int>;
 struct Key {std::uintptr_t source=0;std::uint64_t generation=0,frame=0;std::uint32_t viewport=0;};
 Use ReserveTag(const Key&,void*){return std::make_shared<int>(1);}
 void Accepted(const Use&){} void Forget(const Use&){} void ClearPrepared(){} void Prepared(const Key&){}
};
namespace FrameLifecycle::Dx12 {
 struct InputUseBoundary {
  std::uint64_t Generation(std::uintptr_t){return 1;}
  bool KeepBatch(std::uintptr_t,std::uint64_t,std::initializer_list<void*>){return true;}
  bool MarkVendorExposed(const DLSSGInputUses103::Use&){return true;}
    bool CancelVendorUnexposed(const DLSSGInputUses103::Use&){return true;}
 };
 inline InputUseBoundary& Uses(){static InputUseBoundary boundary;return boundary;}
}
namespace GpuCopyRetirement103 {inline void ObserveUses(void*){}}
bool failCopy=false;
struct DLSSG_Dx12{
 StreamlineInputGeneration streamlineInputGeneration;
 DLSSGInputUses103 _inputUses103;
 OwnedMutex _hudlessWrite;DXGI_FORMAT _hudlessFormat=DXGI_FORMAT_UNKNOWN;GuideFormatState _guideFormat; std::atomic<unsigned> _pendingDisable{};

 std::shared_mutex _resourceMutex[4];std::map<FG_ResourceType,Dx12Resource> _frameResources[4];
 std::map<FG_ResourceType,ID3D12Resource*> _resourceCopy[4];sl::FrameToken* _frameToken=nullptr;
 unsigned _frameCount=19,_viewport=0;bool _noUi[4]={true,true,true,true},_noHudless[4]={true,true,true,true},_noDistortionField[4]={true,true,true,true};
 void* _device=nullptr;int GetIndex(){return _frameCount%4;}bool IsActive(){return true;}bool IsPaused(){return false;}
 bool FlipResource(Dx12Resource*){return false;}void PauseAfterError(){}void SetResourceReady(FG_ResourceType,int){}
 ID3D12Resource owned;
 bool CopyResource(void*,ID3D12Resource*,ID3D12Resource** out,unsigned){if(failCopy)return false;*out=&owned;return true;}
 bool SetResource(Dx12Resource*);
};
"""
driver=r"""
int main(){
 int misses=0,wrongResource=0,cases=0;
 for(bool manual:{false,true})for(bool premult:{false,true})for(bool temporary:{false,true})
 for(unsigned age:{0u,1u,2u})for(bool disabled:{false,true}){
   DLSSG_Dx12 fg;
   const unsigned id=fg._frameCount-age;int slot=id%4;
   ID3D12Resource first,second;
   auto cfg=Config::Instance();cfg->FGDisableUI.v=disabled;cfg->FGDrawUIOverFG.v=manual;cfg->FGUIPremultipliedAlpha.v=premult;
   Dx12Resource r{};r.type=FG_ResourceType::UIColor;r.frameIndex=slot;r.state=16;r.resource=&first;r.cmdList=&fg;
   r.width=1280;r.height=720;r.left=5;r.top=7;r.validity=temporary?FG_ResourceValidity::ValidNow:FG_ResourceValidity::UntilPresent;
   sent.clear();bool ok=fg.SetResource(&r);
   const bool expectTag=!disabled&&!manual&&(temporary||premult);
   bool pass=ok==!disabled && sent.size()==unsigned(expectTag);
   if(expectTag && sent.size()==1){const auto& t=sent[0];pass &= t.type==sl::kBufferTypeUIColorAndAlpha && t.token==id &&
      t.resource==&first && t.state==16 && t.lifetime==(temporary?sl::eOnlyValidNow:sl::eValidUntilPresent) &&
      t.extent.left==5 && t.extent.top==7 && t.extent.width==1280 && t.extent.height==720;}
   misses+=!pass;++cases;
   if(!disabled&&manual&&temporary){
      auto& entry=fg._frameResources[slot][FG_ResourceType::UIColor];if(entry.GetResource()!=&fg.owned)++wrongResource;
      r.resource=&second;r.validity=FG_ResourceValidity::UntilPresent;
      if(!fg.SetResource(&r)||entry.GetResource()!=&second)++wrongResource;
   }
 }
 // A deferred HUD-less copy must survive the provider's internal replay.
 {
    DLSSG_Dx12 fg;ID3D12Resource original;
    State::Instance().fgHudlessCompare=true;Dx12Resource h{};h.resource=&original;h.cmdList=&fg;
    h.type=FG_ResourceType::HudlessColor;h.validity=FG_ResourceValidity::ValidNow;h.state=16;
    if(!fg.SetResource(&h))return 2;
    auto& saved=fg._frameResources[fg.GetIndex()][FG_ResourceType::HudlessColor];
    saved.validity=FG_ResourceValidity::UntilPresentFromDispatch;saved.frameIndex=fg.GetIndex();sent.clear();
    if(!fg.SetResource(&saved)||sent.size()!=1||sent[0].resource!=&fg.owned||sent[0].state!=4)++wrongResource;
 }
 // Interleave current and late frame tags after the current lookup returned its token.
 int wrongFrame=0,unsafeCopy=0;
 {
    static DLSSG_Dx12 fg;static ID3D12Resource first,second;
    auto cfg=Config::Instance();cfg->FGDisableUI.v=false;cfg->FGDrawUIOverFG.v=false;cfg->FGUIPremultipliedAlpha.v=true;
    Dx12Resource current{};current.type=FG_ResourceType::UIColor;current.resource=&first;
    current.validity=FG_ResourceValidity::UntilPresent;current.frameIndex=fg.GetIndex();current.cmdList=&fg;
    static Dx12Resource late=current;late.frameIndex=(current.frameIndex+3)%4;late.resource=&second;
    sent.clear();onToken=[](){fg.SetResource(&late);};
    if(!fg.SetResource(&current)||sent.size()!=2||sent[0].resource!=&second||sent[0].token!=fg._frameCount-1||
       sent[1].resource!=&first||sent[1].token!=fg._frameCount)++wrongFrame;
    cfg->FGDrawUIOverFG.v=true;
    for(auto validity:{FG_ResourceValidity::ValidNow,FG_ResourceValidity::ValidButMakeCopy}){
       Dx12Resource temporary=current;temporary.cmdList=nullptr;temporary.resource=&second;temporary.validity=validity;
       sent.clear();
       if(fg.SetResource(&temporary)||!sent.empty()||
          fg._frameResources[current.frameIndex][current.type].GetResource()!=&first)++unsafeCopy;
    }
 }
 std::printf("interleaved_wrong_frame=%d unsafe_temporary_tags=%d\n",wrongFrame,unsafeCopy);
 std::printf("sdk_cases=%d tag_failures=%d stale_hud_copies=%d\n",cases,misses,wrongResource);
 return misses||wrongResource||wrongFrame||unsafeCopy;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp);cpp=tmp/'tags.cpp';exe=tmp/'tags';cpp.write_text(fixture+body+driver)
    subprocess.run(['g++','-std=c++20','-O2','-I',str(root),str(cpp),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
