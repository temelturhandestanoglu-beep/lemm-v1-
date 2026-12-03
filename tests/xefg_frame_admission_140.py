"""Execute XeFG production helpers and extracted hook branches on the CPU."""
from pathlib import Path
import os, subprocess, tempfile, sys
ROOT=Path(__file__).resolve().parents[1]

def run(source, name):
    source='#include "tests/host_progress_boundary_stub.h"\n'+source
    if 'copyProducer103' in source or 'ObserveInputPresent103(' in source or '_inputUses103' in source:
        source='#include "tests/xefg_consumer_boundary103.h"\n'+source
    if '_inputUses103' in source:
        source=source.replace('struct XeFG_Dx12{','struct XeFG_Dx12{ xefg::InputUses103 _inputUses103; std::uintptr_t _presentOwnerIdentity=1; std::uint64_t _sdkContextGeneration=1; void* _applicationCommandQueue103=this;')
    if 'NoteSdkIdAttempt(' in source:
        header=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.h').read_text()
        note=function(header,'void NoteSdkIdAttempt(')
        source=source.replace('struct XeFG_Dx12{','struct XeFG_Dx12{ unsigned _sdkIdHighWatermark=0;'+note)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d); (p/'probe.cpp').write_text(source)
        subprocess.run(['g++','-std=c++20','-O2','-ffast-math','-Wall','-Wextra','-Werror','-I',str(ROOT),str(p/'probe.cpp'),'-o',str(p/'probe')],check=True)
        subprocess.run([str(p/'probe')],check=True,timeout=20,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        print('PASS',name,flush=True)

def legacy_barrier_regression():
    s=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    if '// Potentially we don\'t need to restore' not in s: return
    a=s.index('// Potentially we don\'t need to restore'); b=s.index('SetResourceReady(type, fIndex);',a)
    run('''#include <cassert>
struct Resource{int state=1;void* cmdList=nullptr;void* resource=nullptr;};
constexpr int D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2;
int barriers=0;void ResourceBarrier(void*,void*,int,int){++barriers;}
int main(){Resource r;auto* inputResource=&r;
'''+s[a:b]+'''assert(barriers==0 && "current SDK until-present null-list must not emit reverse barrier");}''','current SDK null-list COPY_SOURCE')

def function(src,signature):
    a=src.index(signature);b=src.index('{',a);depth=1;e=b+1
    while depth:
        depth+=(src[e]=='{')-(src[e]=='}');e+=1
    return src[a:e]

def caller_regression():
    prelude=r'''#include <cassert>
#include <initializer_list>
#include <optional>
#include <string>
#define LOG_WARN(...)
enum class FG_ResourceType {Depth};
struct R{FG_ResourceType type;void* resource;};
struct G{struct D{void* Get(){return nullptr;}}depth;}guides;
struct FG{int calls=0,deactivated=0;virtual ~FG()=default;bool SetResource(R*){++calls;return false;}void Deactivate(){++deactivated;}};
struct XeFG_Dx12:FG{bool recover=true;bool RecoverableAdmission(){return recover;}};
'''
    src=(ROOT/'OptiScaler/with_dx12/dx9_with_dx12.cpp').read_text()
    a=src.index('    const bool motionTagged = fg->SetResource(&resource);');b=src.index('\n}\n',a)
    run(prelude+'''int main(){XeFG_Dx12 object;FG* fg=&object;R resource;
'''+src[a:b]+'''assert(object.calls==2);assert(object.deactivated==0);}''','DX9 suppressed pair observation')
    for file,pointer in [('OptiScaler/menu/menu_overlay_dx.cpp','fg'),('OptiScaler/with_dx12/dx11_with_dx12_sc.cpp','_fg')]:
        src=(ROOT/file).read_text();block=function(src,'if (!motionTagged || !depthTagged)')
        run(prelude+'int main(){for(bool recover:{true,false}){XeFG_Dx12 object;object.recover=recover;FG* '+pointer+'=&object;[[maybe_unused]] const char* providerName="XeFG";const std::optional<std::string> retiredLine;bool motionTagged=false,depthTagged=false;'+block+'assert(object.deactivated==int(!recover));}}','recoverable caller '+file)

def admission_state_fixture():
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    names=['xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(', 'bool XeFG_Dx12::OpenAdmissionSlot(', 'std::optional<xefg::FrameKey> XeFG_Dx12::BindSourceFrame(',
           'bool XeFG_Dx12::SetResourceForFrame(', 'bool XeFG_Dx12::SuppressAdmission(', 'bool XeFG_Dx12::RearmAdmission(']
    bodies='\n'.join(function(src,n) for n in names)
    # Execute the unchanged admission/probe prefix; GPU work below the prefix is
    # tested separately through TagResourceWithState and CommitPresentTags.
    prefix=src[src.index('bool XeFG_Dx12::SetResourceInternal('):]
    prefix=prefix[:prefix.index('    if (type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor)')]
    prefix+='    return true;\n}\n'
    prelude=r'''#include "tests/host_progress_boundary_stub.h"
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cassert>
#include <atomic>
#include <optional>
#include <map>
#include <shared_mutex>
#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <mutex>
#define BUFFER_COUNT 4
using UINT64=std::uint64_t;
using xefg_swapchain_result_t=int; constexpr int XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
struct Flag{bool value_or_default(){return false;}};
struct Config{Flag FGXeFGDepthInverted,FGOnlyAcceptFirstHudless;static Config* Instance(){static Config c;return &c;}};
enum class FGInput{Upscaler,ForceXeLL};
struct State{FGInput activeFgInput=FGInput::Upscaler;bool fgChanged=false;static State& Instance(){static State s;return s;}};
namespace LegacyLatency{bool CheckTimelineOwner(){return true;}}
namespace XeFGProxy{int calls=0;bool fail=false;int Set(void*,bool){++calls;return fail?-1:0;}auto SetEnabled(){return &Set;}}
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};
enum class FG_ResourceValidity{ValidNow,ValidButMakeCopy,UntilPresent,UntilPresentFromDispatch};
struct Resource{struct Desc{unsigned Width=1920,Height=1080;};Desc GetDesc(){return {};}};
struct Dx12Resource{Resource* resource=nullptr;int frameIndex=-1;unsigned width=1920,height=1080,left=0,top=0;void* cmdList=nullptr;FG_ResourceType type=FG_ResourceType::Depth;FG_ResourceValidity validity=FG_ResourceValidity::UntilPresent;bool waitingExecution=false;int state=1;};
class XeFG_Dx12{public:
 std::uint64_t _admissionEpoch=1,_frameCount=1,_suppressedThrough=0,_probeCompleteSerial=0;
 bool _swapchainDestroyUncertain=false,_admissionFailed=false,_admissionSuppressed=false,_admissionRejected=false,_interpolationFailed=false,_presentPrepared=false,_infiniteDepth=false,_generationOff=false,_initializedReversedDepth=false;
 std::shared_mutex _resourceMutex[4];
 std::map<int,bool> _resourceReady[4];bool _noUi[4]{},_noHudless[4]{};
 xefg::SlotAdmission _admissionSlots[4]{};void* _swapChainContext=this;std::atomic<unsigned> _lastPresentedFrames{4};
 int GetIndex(){return _frameCount%4;}unsigned LatencyFrameId(std::uint64_t f){return f;}
 bool IsActive(){return true;}bool IsPaused(){return false;}void Deactivate(){}
 enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess; xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
 bool OpenAdmissionSlot(int);bool SuppressAdmission();bool RearmAdmission();void NoteAdmissionFailure(int,const char*){}bool SetResourceInternal(Dx12Resource*);
 bool SetResource(Dx12Resource* r){return SetResourceInternal(r);}
 bool SetResourceForFrame(const xefg::FrameKey&,Dx12Resource*);
 std::optional<xefg::FrameKey> BindSourceFrame(std::uint64_t,std::uint32_t);
};
'''
    main=r'''int main(){
 XeFG_Dx12 f;Resource resource;Dx12Resource r;r.resource=&resource;
 auto zero=f.BindSourceFrame(1,0);assert(zero&&zero->sdkId==0);assert(f.SetResourceForFrame(*zero,&r));
 auto bad=*zero;++bad.epoch;assert(!f.SetResourceForFrame(bad,&r));
 bad=*zero;++bad.sourceSerial;assert(!f.SetResourceForFrame(bad,&r));
 assert(!f._admissionSlots[1].poisoned&&f._admissionSlots[1].key==*zero);
 assert(f.SetResourceForFrame(*zero,&r)); // Stale rejection cannot damage the healthy current source.
 assert(!f.BindSourceFrame(2,10));
 r.validity=FG_ResourceValidity::ValidNow;assert(!f.SetResource(&r));
 r.validity=FG_ResourceValidity::ValidButMakeCopy;assert(!f.SetResource(&r));
 r.validity=FG_ResourceValidity::UntilPresent;r.frameIndex=4;assert(!f.SetResource(&r));r.frameIndex=-1;
 f._resourceReady[1][1]=true;assert(f.SuppressAdmission());assert(XeFGProxy::calls==1);assert(f._lastPresentedFrames==0);assert(f._resourceReady[1].empty());
 assert(!f.SetResourceForFrame(*zero,&r));assert(f.SuppressAdmission());assert(XeFGProxy::calls==1);
 for(unsigned serial=2;serial<5;++serial){f._frameCount=serial;assert(!f.SetResource(&r));assert(!f.RearmAdmission());}
 assert(XeFGProxy::calls==1);r.type=FG_ResourceType::Velocity;assert(!f.SetResource(&r));
 assert(f._probeCompleteSerial==4);assert(f._admissionSlots[0].tagged==0);assert(!f.RearmAdmission());
 f._frameCount=5;r.type=FG_ResourceType::Depth;assert(f.SetResource(&r));assert(XeFGProxy::calls==2);assert(!f._admissionSuppressed);
 assert(f.SuppressAdmission());f._frameCount=6;assert(!f.SetResource(&r));r.type=FG_ResourceType::Velocity;assert(!f.SetResource(&r));
 XeFGProxy::fail=true;f._frameCount=7;assert(!f.SetResource(&r));assert(f._admissionFailed&&f._interpolationFailed);
 XeFG_Dx12 g;assert(!g.SuppressAdmission());assert(g._admissionFailed&&!g._admissionSuppressed);
 // A locally rejected constants packet already proved both guide extents. One
 // real-only Present suppresses the old ID; the very next source re-enables.
 XeFGProxy::fail=false;XeFG_Dx12 constants;auto initial=constants.BindSourceFrame(1,80);assert(initial);
 assert(constants.SuppressAdmission());constants._probeCompleteSerial=constants._suppressedThrough;
 assert(constants.SuppressAdmission());assert(!constants.RearmAdmission()); // outer Present is idempotent
 constants._frameCount=2;auto next=constants.BindSourceFrame(2,81);
 assert(next && next->sdkId==81 && !constants._admissionSuppressed);
}'''
    run(prelude+bodies+prefix+main,'extracted source binding / metadata-only suppression / rearm')

def selection_fixture():
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    generic=(ROOT/'OptiScaler/framegen/IFGFeature.cpp').read_text()
    selector=function(generic,'int IFGFeature::GetDispatchIndex(').replace('IFGFeature::','XeFG_Dx12::')
    present=function(src,'bool XeFG_Dx12::Present()')
    prelude=r'''#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cassert>
#include <shared_mutex>
#define LOG_FUNC(...)
#define LOG_DEBUG(...)
#define BUFFER_COUNT 4
using UINT64=std::uint64_t;
namespace LegacyLatency{bool Running(){return false;}bool CheckTimelineOwner(){return true;}}
enum class FG_ResourceType{Depth,Velocity,UIColor,HudlessColor};
struct Config{struct V{unsigned value_or_default(){return 1;}}FGAllowedFrameAhead;static Config* Instance(){static Config c;return &c;}};
struct State{int fgLastFrame=0;static State& Instance(){static State s;return s;}};
struct XeFG_Dx12{
 UINT64 _frameCount=6,_lastDispatchedFrame=4,_admissionEpoch=1;int _lastFGFrame=0;
 std::shared_mutex _resourceMutex[4];bool _presentPrepared=false;xefg::SlotAdmission _admissionSlots[4]{};
 xefg::FrameKey uiKey{1,5,1,5};unsigned selectedUiSlot=99;bool usedUi=false;
 int GetIndex(){return 2;}bool HasResource(FG_ResourceType t,int){return t==FG_ResourceType::Velocity;}
 void Deactivate(){}int GetDispatchIndex(UINT64&);bool Present();
 bool Present(const xefg::FrameKey& key){selectedUiSlot=key.ringIndex;usedUi=uiKey==key;return xefg::MandatoryReady(key,_admissionSlots[key.ringIndex],_frameCount,4);}
};
'''
    # The legacy generic selector's unsigned diff<0 is intentionally unchanged.
    prelude += '\n#pragma GCC diagnostic ignored "-Wtype-limits"\n'
    run(prelude+selector+present+r'''int main(){XeFG_Dx12 f;auto& slot=f._admissionSlots[2];slot.key={1,6,2,6};slot.tagged=xefg::Depth|xefg::Motion;slot.depth=slot.motion={1920,1080};
 assert(f.Present());assert(f.selectedUiSlot==2&&!f.usedUi);assert(f._lastDispatchedFrame==6);
 assert(!f.Present());
 XeFG_Dx12 mismatch;mismatch._admissionSlots[2]=slot;mismatch._admissionSlots[2].key.sourceSerial=5;assert(!mismatch.Present());
}''','extracted production selector / same selected key / foreign-slot UI excluded')


def motion_constants_fixture():
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    start=src.index('    memcpy(constData.projectionMatrix')
    start=src.index('\n',start)+1
    end=src.index('    if (!Config::Instance()->FGSkipReset',start)
    submit=src[start:end]
    run(r'''#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cstdio>
#include <cstddef>
#include "external/xess/inc/xess_fg/xefg_swapchain.h"
using Constants=xefg_swapchain_frame_constant_data_t;
static_assert(offsetof(Constants,motionVectorScaleX)==0x88 && offsetof(Constants,motionVectorScaleY)==0x8c);
unsigned _probeCompleteSerial=0,_suppressedThrough=0,off=0;
bool disableSucceeds=true;
bool SuppressAdmission(){++off;_suppressedThrough=9;return disableSucceeds;}
bool submit(float jx,float jy,float dx,float dy,Constants& constData) {
    unsigned fIndex=0;
    float _jitterX[]={jx},_jitterY[]={jy},_mvScaleX[]={dx},_mvScaleY[]={dy};
'''+submit+r'''    return true;
}
int main() {
 const float inf=std::bit_cast<float>(0x7f800000u),nan=std::bit_cast<float>(0x7fc00001u);
 unsigned acceptedValid=0,invalidAccepted=0,total=0,corrupt=0;
 for (float jx:{-0.5f,0.f,0.5f,0.501f,nan}) for (float jy:{-0.501f,-0.5f,0.25f,inf})
 for (float dx:{-1920.f,0.f,-0.f,1.f,inf}) for (float dy:{-1.f,0.f,-0.f,1080.f,nan}) {
   ++total;
   bool valid=xefg::Finite(jx)&&xefg::Finite(jy)&&std::abs(jx)<=.5f&&std::abs(jy)<=.5f&&xefg::Finite(dx)&&xefg::Finite(dy)&&dx!=0.f&&dy!=0.f;
   Constants c{};const auto oldOff=off;_probeCompleteSerial=0;
   bool ok=submit(jx,jy,dx,dy,c);
   if(!ok && (off!=oldOff+1 || _probeCompleteSerial!=_suppressedThrough)) ++corrupt;
   if(valid&&ok){++acceptedValid;corrupt+=c.jitterOffsetX!=jx||c.jitterOffsetY!=jy||c.motionVectorScaleX!=dx||c.motionVectorScaleY!=dy;}
   if(!valid&&ok)++invalidAccepted;
 }
 disableSucceeds=false;_probeCompleteSerial=0;Constants denied{};
 if(submit(0,0,-0.f,1.f,denied)||_probeCompleteSerial)++corrupt;
 std::printf("motion_constants=%u valid_preserved=%u invalid_admitted=%u corrupted=%u\n",total,acceptedValid,invalidAccepted,corrupt);
 return acceptedValid!=24 || invalidAccepted || corrupt;
}''','XeFG SDK jitter range, signed finite motion scales, invalid zero-axis controls')


def deferred_optional_fixture():
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    tag=function(src,'bool XeFG_Dx12::TagStoredResource(')
    a=src.index('    for (const auto type : { FG_ResourceType::HudlessColor, FG_ResourceType::UIColor })',src.index('bool XeFG_Dx12::Dispatch'))
    branch=src[a:src.index('    auto& state = State::Instance();',a)]
    prelude=r'''#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cassert>
#include <map>
#include <compare>
#define BUFFER_COUNT 4
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0,D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2;
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};
struct Flag{bool value_or_default(){return false;}};struct Config{Flag FGUIPremultipliedAlpha,FGDrawUIOverFG;static Config* Instance(){static Config c;return &c;}};
constexpr unsigned XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA=16;
struct feature_version{int a,b,c;auto operator<=>(const feature_version&)const=default;};
constexpr unsigned XEFG_SWAPCHAIN_RV_ONLY_NOW=1;
struct Resource{void* cmdList=nullptr;int state=1;unsigned width=1920,height=1080;void* copy=nullptr;FrameLifecycle::Dx12::RecordingUse103 copyProducer103;void* GetResource(){return this;}};
struct Data{void* pResource=nullptr;struct Size{unsigned x=0,y=0;}resourceSize;int incomingState=1;unsigned validity=0;};
namespace XeFGProxy{int calls=0,result=0;int Ui(){return 0;}auto SetUiCompositionState(){return &Ui;}int Tag(void*,void*,unsigned,Data*){++calls;return result;}auto D3D12TagFrameResource(){return &Tag;}}
struct XeFG_Dx12{
 bool _slInputFlagsKnown=true;unsigned _slInputFlags=0;
 bool _admissionSuppressed=false,_admissionFailed=false;void* _swapChainContext=this;
 xefg::SlotAdmission _admissionSlots[4]{};std::map<FG_ResourceType,Resource> _frameResources[4];
 std::map<FG_ResourceType,bool> _resourceReady[4];bool _noUi[4]{true,true,true,true},_noHudless[4]{true,true,true,true};
 unsigned _width=1920,_height=1080,_interpolationWidth[4]{1920,1920,1920,1920},_interpolationHeight[4]{1080,1080,1080,1080};
 xefg::ColorRect DisplayRegion()const{return {0,0,_width,_height};}
 xefg::ColorRect ColorRegion(unsigned index)const{return {0,0,_interpolationWidth[index],_interpolationHeight[index]};}
 feature_version Version(){return {1,3,1};}void ResourceBarrier(void*,void*,int,int){assert(false);}
 Data GetResourceData(FG_ResourceType type,unsigned index){auto& r=_frameResources[index].at(type);return {r.GetResource(),{r.width,r.height},r.state};}
 void SetResourceReady(FG_ResourceType type,unsigned index){_resourceReady[index][type]=true;}
 bool TagStoredResource(FG_ResourceType,const xefg::FrameKey&);bool DispatchOptional(const xefg::FrameKey&);
 void Stage(const xefg::FrameKey& key){auto& slot=_admissionSlots[key.ringIndex];slot.key=key;slot.staged=xefg::Hudless|xefg::UI;_frameResources[key.ringIndex][FG_ResourceType::HudlessColor]={};_frameResources[key.ringIndex][FG_ResourceType::UIColor]={};}
};
'''
    run(prelude+tag+'\nbool XeFG_Dx12::DispatchOptional(const xefg::FrameKey& key){const auto fIndex=key.ringIndex;\n'+branch+'return true;}\n'+r'''int main(){xefg::FrameKey key{1,1,1,7};
 XeFG_Dx12 good;good.Stage(key);assert(good._noUi[1]&&good._noHudless[1]);assert(good.DispatchOptional(key));
 assert(XeFGProxy::calls==2);assert(!good._noUi[1]&&!good._noHudless[1]);assert(good._resourceReady[1].at(FG_ResourceType::HudlessColor));assert(good._resourceReady[1].at(FG_ResourceType::UIColor));
 good._frameResources[1][FG_ResourceType::UIColor].width=1280;assert(!good.DispatchOptional(key));assert(good._admissionSlots[1].poisoned);
 XeFG_Dx12 failed;failed.Stage(key);XeFGProxy::result=-1;assert(!failed.DispatchOptional(key));assert(failed._admissionSlots[1].poisoned);assert(failed._sdkIdHighWatermark==key.sdkId);
 assert(failed._resourceReady[1].empty()&&failed._noUi[1]&&failed._noHudless[1]);auto calls=XeFGProxy::calls;XeFGProxy::result=0;
 assert(!failed.DispatchOptional(key));assert(calls==XeFGProxy::calls&&failed._resourceReady[1].empty());
 XeFG_Dx12 missing;missing.Stage(key);missing._frameResources[1][FG_ResourceType::HudlessColor].width=1280;missing._frameResources[1][FG_ResourceType::UIColor].width=1280;
 assert(missing.DispatchOptional(key));assert(missing._resourceReady[1].empty());assert(!missing._admissionSlots[1].poisoned);
}''','extracted staged UntilPresent optional tags / success readiness / poisoned and absent negatives')


def replacement_fixture(concurrent=False, cropped=False):
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    bodies='\n'.join(function(src,n) for n in ['bool XeFG_Dx12::SetResource(Dx12Resource*',
        'bool XeFG_Dx12::SetResourceInternal(', 'bool XeFG_Dx12::TagStoredResource('])
    dispatch=function(src,'bool XeFG_Dx12::Dispatch(const xefg::FrameKey& key,')
    # Real optional admission and final SDK commit; only camera/config assembly is stubbed.
    commit=dispatch[dispatch.index('    const bool committed = xefg::CommitPresentTags'):]
    dispatch=dispatch[:dispatch.index('    auto& state = State::Instance();')]+ 'auto frameId=key.sdkId;ConstantsData constData{};auto tagBackbuffer=[] {return true;};\n'+commit
    color_region='\n'.join(function(src,signature) for signature in
        ['xefg::ColorRect XeFG_Dx12::DisplayRegion(', 'xefg::ColorRect XeFG_Dx12::ColorRegion('])
    present=function(src,'bool XeFG_Dx12::Present(const xefg::FrameKey& key)')
    submit=function((ROOT/'OptiScaler/framegen/IFGFeature_Dx12.cpp').read_text(),'bool IFGFeature_Dx12::SubmitUICommandList(').replace('IFGFeature_Dx12::','XeFG_Dx12::')
    resource=function((ROOT/'OptiScaler/framegen/IFGFeature_Dx12.h').read_text(),'struct Dx12Resource')+';\n'
    prelude=r'''#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <cassert>
#include <atomic>
#include <map>
#include <compare>
#include <memory>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <vector>
#include <functional>
#include <optional>
#include <cstdio>
#include <limits>
#define FAILED(x) ((x)<0)
#define LOG_INFO(...)
#define LOG_FUNC(...)
template<class... T>void Log(const T&...){}
namespace magic_enum{template<class T>int enum_name(T){return 0;}}
#define LOG_DEBUG(...) Log(__VA_ARGS__)
#define LOG_TRACE(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define BUFFER_COUNT 4
using UINT=unsigned;using UINT64=std::uint64_t;
using D3D12_RESOURCE_STATES=int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0,D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=3;
struct ID3D12GraphicsCommandList{int Close(){return 0;}};using ID3D12CommandList=ID3D12GraphicsCommandList;struct IDXGISwapChain3{};constexpr int S_OK=0;
struct Queue{int submits=0;void ExecuteCommandLists(int,ID3D12CommandList**) {++submits;}int Signal(void*,std::uint64_t){return 0;}};
// Actual copy lifetime is covered by test_ifg_copy_consumers103; this fixture
// owns source-admission transactions and uses its explicit native-copy boundary.
constexpr int DXGI_FORMAT_UNKNOWN=0;
struct ID3D12Resource{int image=0;struct Desc{unsigned Width=1920,Height=1080;int Format=DXGI_FORMAT_UNKNOWN;};Desc GetDesc(){return {};}void SetName(const wchar_t*){}};
namespace std{template<class... T>wstring format(const wchar_t* f,T...){return f;}}
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor,Distortion};
enum class FG_ResourceValidity{ValidNow,ValidButMakeCopy,UntilPresent,UntilPresentFromDispatch};
enum class FGInput{Upscaler,ForceXeLL,Other};
constexpr unsigned XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA=16;
struct Flag{bool value=false;bool value_or_default(){return value;}};
struct Config{std::optional<int> FGRectLeft,FGRectTop,FGRectWidth,FGRectHeight; Flag FGDisableHudless,FGOnlyAcceptFirstHudless,FGDisableUI,FGDrawUIOverFG,FGResourceFlip,FGXeFGDepthInverted,FGUIPremultipliedAlpha;static Config* Instance(){static Config c;return &c;}};
struct State{void* currentFGSwapchain=nullptr;struct {struct {unsigned Width=0, Height=0;} BufferDesc;}currentSwapchainDesc; bool fgHudlessCompare=false;FGInput activeFgInput=FGInput::Upscaler;static State& Instance(){static State s;return s;}};
namespace LegacyLatency{bool CheckTimelineOwner(){return true;}}
struct feature_version{int a,b,c;auto operator<=>(const feature_version&)const=default;};
constexpr unsigned XEFG_SWAPCHAIN_RV_ONLY_NOW=1;
struct Data{ID3D12Resource* pResource=nullptr;struct Size{unsigned x=0,y=0;}resourceSize;int incomingState=1;unsigned validity=0;};
std::function<void()> copyHook,tagHook,idHook;
struct ConstantsData{bool resetHistory=false;};
namespace XeFGProxy{int commits=0;int Constants(void*,unsigned,ConstantsData*){return 0;}auto TagFrameConstants(){return &Constants;}int Id(void*,unsigned){if(idHook)idHook();++commits;return 0;}auto SetPresentId(){return &Id;}int calls=0,result=0;ID3D12Resource* last=nullptr;int Ui(){return 0;}auto SetUiCompositionState(){return &Ui;}int Tag(void*,void*,unsigned,Data* data){++calls;last=data->pResource;if(tagHook)tagHook();return result;}auto D3D12TagFrameResource(){return &Tag;}}
struct DI_Dx12{DI_Dx12(const char*,void*){}bool IsInit(){return false;}bool CreateBufferResource(void*,ID3D12Resource*,UINT64,UINT,int){return false;}ID3D12Resource* Buffer(){return nullptr;}bool SetBufferState(ID3D12GraphicsCommandList*,int){return true;}bool Dispatch(ID3D12GraphicsCommandList*,ID3D12Resource*,ID3D12Resource*){return false;}};
int uiDraws=0,hudDraws=0;
struct RuiRegion{unsigned left,top;UINT64 width;unsigned height,targetLeft,targetTop;};
struct PresentDrawResources{unsigned slot;};
RuiRegion lastRegion{};unsigned lastRecording=99,lastResourcesSlot=99;
bool drawnPremult=false;
struct RUI_Dx12{bool premult;RUI_Dx12(const char*,void*,bool pm):premult(pm){}bool IsPreMultipliedAlpha(){return premult;}bool IsInit(){return true;}bool Dispatch(IDXGISwapChain3*,ID3D12GraphicsCommandList*,ID3D12Resource*,int,unsigned slot,RuiRegion region,PresentDrawResources& resources){lastResourcesSlot=resources.slot;++uiDraws;lastRecording=slot;lastRegion=region;drawnPremult=premult;return true;}};
struct HC_Dx12{HC_Dx12(const char*,void*){}bool IsInit(){return true;}void Dispatch(IDXGISwapChain3*,ID3D12GraphicsCommandList*,ID3D12Resource*,int,unsigned,PresentDrawResources&){++hudDraws;}};
'''
    cls=r'''struct XeFG_Dx12{
 enum class SdkGeneration{Off,On};SdkGeneration _sdkGeneration=SdkGeneration::On;
 std::atomic<int> _motionFormat{DXGI_FORMAT_UNKNOWN},_depthFormat{DXGI_FORMAT_UNKNOWN};
 std::atomic<UINT64> _guideFormatChanges{},_missingGuideFrames{};
 xefg::CutContinuity _finalImageContinuity;
 bool _presentPrepared=false;xefg::FrameKey _preparedFrame{};bool _scCommandListResetted[4]{};ID3D12GraphicsCommandList list,*_scCommandList[4]{};Queue queue,*_gameCommandQueue=&queue;void* _swapChain=nullptr;int _fgFramePresentId=0;int& uiSubmissions=queue.submits;
 UINT64 _uiAllocatorFenceValues[4]{},_uiFenceValue=0;bool _uiCommandListResetted[4]{};ID3D12GraphicsCommandList* _uiCommandList[4]{&list,&list,&list,&list};void* _uiFence=this;
 bool _uiSlotUnavailable103[4]{},_uiEmptyRecording103[4]{};void* _uiCommandAllocator[4]{};
 std::vector<FrameLifecycle::Dx12::RecordingUse103> _uiRetiredRecordings103[4];
 bool EndOwnedRecording103(ID3D12GraphicsCommandList*,void*,std::vector<FrameLifecycle::Dx12::RecordingUse103>&){return true;}
 std::unique_ptr<RUI_Dx12> _renderUI;std::unique_ptr<HC_Dx12> _hudlessCompare;
 bool _slInputFlagsKnown=true;unsigned _slInputFlags=XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;
 xefg::ColorRect DisplayRegion() const;xefg::ColorRect ColorRegion(unsigned index) const;
 ID3D12GraphicsCommandList* GetSCCommandList(unsigned){return &list;}bool SubmitUICommandList(unsigned);bool RearmAdmission(){return true;}void NoteAdmissionFailure(int,const char*){}
 PresentDrawResources retained[4]{{0},{1},{2},{3}};
 struct SCRecording{XeFG_Dx12& f;unsigned preferred;PresentDrawResources& Resources(){return f.retained[(preferred+1)%4];}ID3D12GraphicsCommandList* Get(unsigned* slot=nullptr){if(slot)*slot=(preferred+1)%4;return &f.list;}bool Submit(){return true;}void CancelEmpty(){}};
 bool Present(const xefg::FrameKey&);
 bool _admissionSuppressed=false,_admissionFailed=false,_admissionRejected=false,_interpolationFailed=false;void* _swapChainContext=this;void* _device=nullptr;
 UINT64 _frameCount=1,_admissionEpoch=1,_suppressedThrough=0,_probeCompleteSerial=0;
 xefg::SlotAdmission _admissionSlots[4]{};std::map<FG_ResourceType,Dx12Resource> _frameResources[4];
 std::map<FG_ResourceType,bool> _resourceReady[4];std::map<FG_ResourceType,ID3D12Resource*> _resourceCopy[4];
 std::shared_mutex _resourceMutex[4];bool _noUi[4]{true,true,true,true},_noHudless[4]{true,true,true,true},_noDistortionField[4]{true,true,true,true};
 unsigned _width=1920,_height=1080,_interpolationWidth[4]{1920,1920,1920,1920},_interpolationHeight[4]{1080,1080,1080,1080};
 std::optional<unsigned> _interpolationLeft[4],_interpolationTop[4];
 std::unique_ptr<DI_Dx12> _depthInvert;std::vector<std::unique_ptr<ID3D12Resource>> copies;int copyCalls=0;bool copyFails=false,clearCopyOnFailure=false;
 bool IsActive(){return true;}bool IsPaused(){return false;}bool WaitingExecution(unsigned){return false;}void Deactivate(){}
 int GetIndex(){return _frameCount%4;}bool OpenAdmissionSlot(int index){return index>=0&&index<4&&_admissionSlots[index].key.sourceSerial==_frameCount;}
 feature_version Version(){return {1,3,1};}void ResourceBarrier(void*,void*,int,int){}bool FlipResource(Dx12Resource*){assert(false);return false;}
 ID3D12GraphicsCommandList* GetUICommandList(int){return nullptr;}
 bool CopyResource(ID3D12GraphicsCommandList*,ID3D12Resource* source,ID3D12Resource** target,int){++copyCalls;if(copyHook)copyHook();if(copyFails){if(clearCopyOnFailure)*target=nullptr;return false;}if(!*target){copies.emplace_back(std::make_unique<ID3D12Resource>());*target=copies.back().get();}(*target)->image=source->image;return true;}
 Data GetResourceData(FG_ResourceType type,unsigned index){auto& r=_frameResources[index].at(type);return {r.GetResource(),{unsigned(r.width),r.height},r.state};}
 void SetResourceReady(FG_ResourceType type,unsigned index){_resourceReady[index][type]=true;}
 bool TagStoredResource(FG_ResourceType,const xefg::FrameKey&);bool SetResource(Dx12Resource*);bool SetResourceInternal(Dx12Resource*);bool Dispatch(const xefg::FrameKey&,const std::unique_lock<std::shared_mutex>&);
 bool Dispatch(const xefg::FrameKey& key){std::unique_lock<std::shared_mutex> lock(_resourceMutex[key.ringIndex]);return Dispatch(key,lock);}
 xefg::FrameKey Begin(UINT64 serial,ID3D12Resource* depth,ID3D12Resource* motion,FG_ResourceValidity validity=FG_ResourceValidity::UntilPresent,ID3D12GraphicsCommandList* cmd=nullptr){_frameCount=serial;auto index=GetIndex();auto& slot=_admissionSlots[index];slot={};slot.key={1,serial,unsigned(index),unsigned(serial)};_frameResources[index].clear();_resourceReady[index].clear();Dx12Resource r{};r.width=1920;r.height=1080;r.state=1;r.validity=validity;r.cmdList=cmd;r.type=FG_ResourceType::Depth;r.resource=depth;assert(SetResource(&r));r.type=FG_ResourceType::Velocity;r.resource=motion;assert(SetResource(&r));return slot.key;}
};
'''
    main=r'''int main(){ID3D12Resource depth{1},motion{2},a{3},b{4};ID3D12GraphicsCommandList list;
 // Mandatory duplicates retain the pointer/rectangle boundary, ignoring state/list/lifetime differences.
 for(auto type:{FG_ResourceType::Depth,FG_ResourceType::Velocity})for(bool initiallyTransient:{false,true})for(int variant=0;variant<8;++variant){
  ID3D12GraphicsCommandList otherList;auto validity=initiallyTransient?FG_ResourceValidity::ValidNow:FG_ResourceValidity::UntilPresent;
  XeFG_Dx12 f;auto key=f.Begin(1,&depth,&motion,validity,initiallyTransient?&list:nullptr);Dx12Resource r{};r.type=type;r.resource=type==FG_ResourceType::Depth?&depth:&motion;
  r.width=1920;r.height=1080;r.state=1;r.validity=validity;r.cmdList=initiallyTransient?&list:nullptr;
  if(variant==0)r.state=2;
  if(variant==1){r.validity=FG_ResourceValidity::ValidNow;r.cmdList=&otherList;}
  if(variant==2){r.validity=FG_ResourceValidity::ValidButMakeCopy;r.cmdList=&list;}
  if(variant==3)r.width=1280;
  if(variant==4)r.left=1;
  if(variant==5)r.top=1;
  if(variant==6)r.resource=&b;
  if(variant==7)r.height=720;
  auto calls=XeFGProxy::calls;assert(!f.SetResource(&r));assert(f._admissionSlots[1].poisoned==(variant>=3));
  assert(XeFGProxy::calls==calls&&f.copyCalls==0);assert(f.Dispatch(key)==(variant<3));
  auto healthy=f.Begin(2,&depth,&motion);assert(f.Dispatch(healthy));
 }
 for(auto type:{FG_ResourceType::UIColor,FG_ResourceType::HudlessColor}){
  *Config::Instance()={};XeFG_Dx12 f;auto key=f.Begin(1,&depth,&motion);
  Dx12Resource repeatDepth{};repeatDepth.type=FG_ResourceType::Depth;repeatDepth.resource=&depth;repeatDepth.width=1920;repeatDepth.height=1080;repeatDepth.state=1;repeatDepth.validity=FG_ResourceValidity::UntilPresent;
  assert(!f.SetResource(&repeatDepth));assert(!f._admissionSlots[1].poisoned); // Retain mandatory duplicate policy.
  Dx12Resource input{};input.type=type;input.resource=&a;input.width=1920;input.height=1080;input.state=1;input.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  assert(f.SetResource(&input));auto calls=XeFGProxy::calls;assert(XeFGProxy::last==&a);
  input.resource=&b;input.validity=FG_ResourceValidity::UntilPresent;
  assert(!f.SetResource(&input) && "successful incompatible replacement must be rejected before descriptor mutation");
  assert(f._admissionSlots[1].poisoned);assert(f._frameResources[1].at(type).resource==&a);assert(XeFGProxy::calls==calls);assert(!f.Dispatch(key));
  auto healthy=f.Begin(2,&depth,&motion);input.resource=&b;assert(f.SetResource(&input));assert(f.Dispatch(healthy));
 }
 // Before SDK tagging, a permitted replacement must stop selecting the old copy.
 *Config::Instance()={};XeFG_Dx12 staged;auto key=staged.Begin(1,&depth,&motion);
 Dx12Resource input{};input.type=FG_ResourceType::UIColor;input.resource=&a;input.width=1920;input.height=1080;input.state=1;input.validity=FG_ResourceValidity::ValidButMakeCopy;input.cmdList=&list;
 assert(staged.SetResource(&input));auto copy=staged._frameResources[1].at(input.type).GetResource();assert(copy!=&a&&copy->image==3);
 input.resource=&b;input.validity=FG_ResourceValidity::UntilPresent;input.cmdList=nullptr;
 assert(staged.SetResource(&input));assert(staged._frameResources[1].at(input.type).GetResource()==&b);assert(staged.Dispatch(key));assert(XeFGProxy::last==&b);
 // Explicit first-only ignores B at staging AND after tagging without poisoning A.
 for(bool alreadyTagged:{false,true}){
  *Config::Instance()={};Config::Instance()->FGOnlyAcceptFirstHudless.value=true;
  XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.type=FG_ResourceType::HudlessColor;input.resource=&a;input.state=1;input.cmdList=nullptr;
  input.validity=alreadyTagged?FG_ResourceValidity::UntilPresentFromDispatch:FG_ResourceValidity::UntilPresent;
  assert(f.SetResource(&input));auto calls=XeFGProxy::calls;input.resource=&b;input.validity=FG_ResourceValidity::UntilPresent;
  assert(!f.SetResource(&input));assert(!f._admissionSlots[1].poisoned);assert(f._frameResources[1].at(input.type).resource==&a);
  assert(XeFGProxy::calls==calls&&f.copyCalls==0);assert(f.Dispatch(k));assert(XeFGProxy::last==&a);
 }
 // The existing FromDispatch exception allows replacement, so the SDK-tagged A must be poisoned.
 {XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.resource=&a;input.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  assert(f.SetResource(&input));input.resource=&b;assert(!f.SetResource(&input));assert(f._admissionSlots[1].poisoned);assert(!f.Dispatch(k));}
 // An untagged override still replaces A, preserving the explicit first-only exception.
 {XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.resource=&a;input.validity=FG_ResourceValidity::UntilPresent;
  assert(f.SetResource(&input));input.resource=&b;input.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  assert(f.SetResource(&input));assert(f.Dispatch(k));assert(XeFGProxy::last==&b);}
 // Tag/copy failure and even invalid candidate metadata cannot mutate tagged A.
 for(auto type:{FG_ResourceType::UIColor,FG_ResourceType::HudlessColor})for(int invalid:{0,1,2}){
  *Config::Instance()={};XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.type=type;input.resource=&a;input.width=1920;input.height=1080;input.state=1;input.cmdList=nullptr;input.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  assert(f.SetResource(&input));auto calls=XeFGProxy::calls;input.resource=&b;input.validity=FG_ResourceValidity::ValidButMakeCopy;input.cmdList=&list;f.copyFails=true;
  if(invalid==1)input.width=0;
  if(invalid==2)input.resource=nullptr;
  assert(!f.SetResource(&input));assert(f._admissionSlots[1].poisoned);assert(f.copyCalls==0&&XeFGProxy::calls==calls);
  assert(f._frameResources[1].at(type).GetResource()==&a);assert(!f.Dispatch(k));
 }
 // Same declaration is idempotent and cannot overwrite an already-tagged copy.
 for(auto type:{FG_ResourceType::UIColor,FG_ResourceType::HudlessColor}){
  *Config::Instance()={};XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.type=type;input.resource=&a;input.width=1920;input.height=1080;input.state=1;input.cmdList=&list;input.validity=FG_ResourceValidity::ValidButMakeCopy;
  assert(f.SetResource(&input));assert(f.TagStoredResource(type,k));auto copied=f._frameResources[1].at(type).GetResource();auto oldImage=copied->image;auto calls=XeFGProxy::calls;auto copies=f.copyCalls;
  a.image=99;assert(f.SetResource(&input));assert(!f._admissionSlots[1].poisoned);assert(copied->image==oldImage&&f.copyCalls==copies&&XeFGProxy::calls==calls);
  input.resource=&b;f.copyFails=true;assert(!f.SetResource(&input));assert(f._admissionSlots[1].poisoned);assert(f.copyCalls==copies&&XeFGProxy::calls==calls);
  assert(f._frameResources[1].at(type).GetResource()==copied&&copied->image==oldImage);assert(!f.Dispatch(k));a.image=3;
 }
 // A failed untagged replacement copy discards its old staging; no stale-copy fallback.
 {XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.type=FG_ResourceType::UIColor;input.resource=&a;input.cmdList=&list;input.validity=FG_ResourceValidity::ValidButMakeCopy;
  assert(f.SetResource(&input));input.resource=&b;f.copyFails=f.clearCopyOnFailure=true;assert(!f.SetResource(&input));
  assert(!(f._admissionSlots[1].staged&xefg::UI)&&f._resourceCopy[1].at(input.type)==nullptr);
  assert(!f._frameResources[1].contains(input.type)&&!f._resourceReady[1].contains(input.type));assert(f.Dispatch(k));}
 // First SDK-tag failure is still a whole-ID rejection; a fresh other key survives.
 {XeFG_Dx12 f;auto k=f.Begin(1,&depth,&motion);input.type=FG_ResourceType::UIColor;input.resource=&a;input.cmdList=nullptr;input.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  XeFGProxy::result=-1;assert(!f.SetResource(&input));assert(f._admissionSlots[1].poisoned);assert(!f._resourceReady[1].contains(input.type));assert(!f.Dispatch(k));
  XeFGProxy::result=0;auto healthy=f.Begin(2,&depth,&motion);assert(f.SetResource(&input));assert(f.Dispatch(healthy));}
}'''
    source=prelude+resource+cls+color_region+bodies+submit+dispatch+present+main
    if cropped:
        run(source[:source.index('int main()')]+(ROOT/'tests/xefg_color_region_159.inc').read_text(),
            'actual XeFG optional tagging / letterbox / manual draw rectangle')
    elif concurrent:
        interleaving_fixture(source)
    else:
        run(source,'actual SetResourceInternal optional replacements / mandatory declaration variations / final SDK commit')


def interleaving_fixture(source):
    # Substitute only the mutex type, retaining a real shared_mutex underneath.
    # Its failed try_lock reports contention; the latch never requires an unsafe
    # Dispatch to finish while a producer still owns the selected slot.
    observer=r"""
#include <thread>
#include <latch>
#include <cstdio>
thread_local std::latch* contended=nullptr;
struct ProbeSharedMutex {
 std::shared_mutex mutex;
 void lock(){if(!mutex.try_lock()){if(contended)contended->count_down();mutex.lock();}}
 void unlock(){mutex.unlock();}
 void lock_shared(){mutex.lock_shared();}void unlock_shared(){mutex.unlock_shared();}
};
"""
    source=source[:source.index('int main()')].replace('std::shared_mutex','ProbeSharedMutex')
    # Observer's dependency is the real standard mutex, not itself.
    source=source.replace('#define LOG_FUNC',observer+'\n#define LOG_FUNC',1)
    main=r"""int main(){
 ID3D12Resource depth{1},motion{2},a{3},b{4};ID3D12GraphicsCommandList list;
 for(auto type:{FG_ResourceType::UIColor,FG_ResourceType::HudlessColor})
 for(bool copiedStage:{false,true})for(bool producerFirst:{false,true}){
  *Config::Instance()={};Config::Instance()->FGDrawUIOverFG.value=true;State::Instance().fgHudlessCompare=true;
  XeFG_Dx12 f;auto key=f.Begin(1,&depth,&motion);
  f._renderUI=std::make_unique<RUI_Dx12>("test",nullptr,false);f._hudlessCompare=std::make_unique<HC_Dx12>("test",nullptr);
  Dx12Resource first{};first.type=type;first.resource=&a;first.width=1920;first.height=1080;first.state=1;
  first.validity=copiedStage?FG_ResourceValidity::ValidButMakeCopy:FG_ResourceValidity::UntilPresent;first.cmdList=copiedStage?&list:nullptr;
  assert(f.SetResource(&first));f._uiCommandListResetted[1]=true;auto replacement=first;replacement.resource=&b;replacement.validity=FG_ResourceValidity::ValidButMakeCopy;replacement.cmdList=&list;
  std::latch entered(1),release(1),blocked(1);bool accepted=false,admitted=false;auto commits=XeFGProxy::commits;auto copies=f.copyCalls;auto uiBefore=uiDraws,hudBefore=hudDraws;
  if(producerFirst){
   copyHook=[&]{entered.count_down();release.wait();};
   std::thread producer([&]{accepted=f.SetResource(&replacement);});entered.wait();
   std::thread presenter([&]{contended=&blocked;admitted=f.Present(key);});blocked.wait();
   assert(XeFGProxy::commits==commits);release.count_down();producer.join();presenter.join();
   assert(accepted&&admitted&&!f._admissionSlots[1].poisoned&&f.copyCalls==copies+1);
  }else{
   idHook=[&]{entered.count_down();release.wait();};
   std::thread presenter([&]{admitted=f.Present(key);});entered.wait();
   std::thread producer([&]{contended=&blocked;accepted=f.SetResource(&replacement);});blocked.wait();
   assert(f.copyCalls==copies);release.count_down();presenter.join();producer.join();
   assert(!accepted&&admitted&&f._admissionSlots[1].poisoned&&f.copyCalls==copies);
  }
  copyHook={};idHook={};auto local=f._frameResources[1].at(type).GetResource();
  assert(XeFGProxy::last==local&&local->image==(producerFirst?4:3));assert(XeFGProxy::commits==commits+1);
  assert(f._presentPrepared&&f._preparedFrame==key&&f.uiSubmissions==1);
  assert(uiDraws==uiBefore+int(type==FG_ResourceType::UIColor)&&hudDraws==hudBefore+int(type==FG_ResourceType::HudlessColor));
  std::printf("%s %s copiedStage=%d accepted=%d committed=1 sdkImage=%d localImage=%d\n",type==FG_ResourceType::UIColor?"UI":"HUD",producerFirst?"producer-first":"present-first",copiedStage,accepted,XeFGProxy::last->image,local->image);
  auto healthy=f.Begin(2,&depth,&motion);assert(f.Present(healthy));
 }
 // Token must own this exact ring's mutex; owning another ring is insufficient.
 {XeFG_Dx12 f;auto key=f.Begin(1,&depth,&motion);auto commits=XeFGProxy::commits;
  std::unique_lock<ProbeSharedMutex> empty;assert(!f.Dispatch(key,empty));
  std::unique_lock<ProbeSharedMutex> wrong(f._resourceMutex[2]);assert(!f.Dispatch(key,wrong));
  assert(!f._admissionSlots[1].attempted&&XeFGProxy::commits==commits);wrong.unlock();assert(f.Present(key));}
 // Acquisition can wait: reject an obsolete selected key before UI or SDK work.
 {XeFG_Dx12 f;auto key=f.Begin(1,&depth,&motion);std::latch blocked(1);bool admitted=true;
  Dx12Resource ui{};ui.type=FG_ResourceType::UIColor;ui.resource=&a;ui.width=1920;ui.height=1080;ui.validity=FG_ResourceValidity::UntilPresent;
  assert(f.SetResource(&ui));f._renderUI=std::make_unique<RUI_Dx12>("test",nullptr,false);auto draws=uiDraws;
  std::unique_lock<ProbeSharedMutex> producer(f._resourceMutex[1]);auto calls=XeFGProxy::calls,commits=XeFGProxy::commits;
  std::thread presenter([&]{contended=&blocked;admitted=f.Present(key);});blocked.wait();
  ++f._admissionSlots[1].key.sdkId;producer.unlock();presenter.join();
  assert(!admitted&&uiDraws==draws&&f.uiSubmissions==0&&XeFGProxy::calls==calls&&XeFGProxy::commits==commits);
  auto healthy=f.Begin(2,&depth,&motion);assert(f.Present(healthy));}
} """
    run(source+main,'actual Present slot transaction / producer-first and present-first / wrong-ring token / post-lock revalidation')


def ticket_fixture():
    src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    methods='\n'.join(function(src,n) for n in ['std::uintptr_t XeFG_Dx12::PresentOwnerIdentity(', 'XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource(', 'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(IDXGISwapChain*', 'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource&',
        'bool XeFG_Dx12::QualifyPresentReceipt(', 'bool XeFG_Dx12::PublishPresentStatus(', 'void XeFG_Dx12::BeginPresentAdmission('])
    prelude=r'''#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include "OptiScaler/framegen/xefg/XeFG_DynamicSamples.h"
#include <cassert>
#include <atomic>
using HRESULT=std::int32_t;using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
constexpr int S_OK=0;
#define IID_PPV_ARGS(p) p
struct IUnknown{IUnknown* owner=this;int references=1;bool fail=false;int QueryInterface(IUnknown** p){if(fail){*p=nullptr;return -1;}*p=owner;++owner->references;return 0;}void Release(){--references;}};
struct IDXGISwapChain:IUnknown{};
struct xefg_swapchain_present_status_t{unsigned framesPresented=0;int frameGenResult=0;};
struct XeFG_Dx12{
 struct PresentSource{std::uintptr_t owner=0;std::uint64_t epoch=0;bool foreign=false;explicit operator bool() const{return owner&&epoch;}};
 PresentSource QualifyPresentSource(IDXGISwapChain*) const;
 struct PresentTicket{xefg::PresentTicket sample{};xefg::FrameKey frame{};std::uintptr_t sourceOwner=0;bool prepared=false;};
 xefg::DynamicSamples _dynamicSamples;xefg::FrameKey _preparedFrame{1,5,1,9};
 std::uint64_t _admissionEpoch=1,_successfulPresents=0;
 bool _presentPrepared=true,_generationOff=false,_admissionSuppressed=false;
 std::atomic<unsigned> _lastPresentedFrames{0};void* _swapChainContext=this;IDXGISwapChain chain,*_swapChain=&chain;
 bool _swapchainDestroyUncertain=false;std::uintptr_t _presentOwnerIdentity=reinterpret_cast<std::uintptr_t>(&chain);
 static std::uintptr_t PresentOwnerIdentity(IUnknown*);
 bool IsActive(){return true;}bool IsPaused(){return false;}int AcceptedInterpolationCount(){return 1;}
 PresentTicket CapturePresentTicket(IDXGISwapChain*);
 PresentTicket CapturePresentTicket(const PresentSource&);
 bool QualifyPresentReceipt(const PresentTicket&,HRESULT) const;
 bool PublishPresentStatus(const PresentTicket&,HRESULT,int,const xefg_swapchain_present_status_t&);
 void BeginPresentAdmission();
};
'''
    run(prelude+methods+r'''int main(){
 XeFG_Dx12 f;auto t=f.CapturePresentTicket(f._swapChain);
 assert(f.PublishPresentStatus(t,0,0,{2}));assert(f._lastPresentedFrames==2);
 assert(!f.PublishPresentStatus(t,-1,0,{2}));assert(f._lastPresentedFrames==0);
 t=f.CapturePresentTicket(f._swapChain);assert(f.PublishPresentStatus(t,0,0,{0}));assert(f._lastPresentedFrames==0);
 assert(!f.PublishPresentStatus(t,1,0,{2})); // DXGI_STATUS_OCCLUDED
 assert(!f.PublishPresentStatus(t,0,-1,{2}));
 assert(!f.PublishPresentStatus(t,0,0,{2,-1}));
 auto bad=t;++bad.frame.sdkId;assert(!f.PublishPresentStatus(bad,0,0,{2}));
 bad=t;++bad.sourceOwner;assert(!f.PublishPresentStatus(bad,0,0,{2}));
 f.BeginPresentAdmission();assert(!f.PublishPresentStatus(t,0,0,{2}));
 f._presentPrepared=true;++f._admissionEpoch;assert(!f.PublishPresentStatus(t,0,0,{2}));
 f._preparedFrame.epoch=f._admissionEpoch;f._dynamicSamples.Reset();t=f.CapturePresentTicket(f._swapChain);
 assert(f.PublishPresentStatus(t,0,0,{1}));
 IDXGISwapChain sameOwnerAlias;sameOwnerAlias.owner=f._swapChain->owner;
 t=f.CapturePresentTicket(&sameOwnerAlias);assert(f.PublishPresentStatus(t,0,0,{2}));
 assert(f.chain.references==1&&sameOwnerAlias.references==1);
 IDXGISwapChain foreignOwner;t=f.CapturePresentTicket(&foreignOwner);assert(!f.PublishPresentStatus(t,0,0,{2}));assert(foreignOwner.references==1);
 sameOwnerAlias.fail=true;t=f.CapturePresentTicket(&sameOwnerAlias);assert(!f.PublishPresentStatus(t,0,0,{2}));assert(f.chain.references==1);
 auto surviving=f._presentOwnerIdentity;
 f._presentOwnerIdentity=0;t=f.CapturePresentTicket(f._swapChain);assert(!f.PublishPresentStatus(t,0,0,{2}));assert(f.chain.references==1);
 f._presentOwnerIdentity=surviving;t=f.CapturePresentTicket(f._swapChain);assert(f.PublishPresentStatus(t,0,0,{2}));
 auto qualified=f.QualifyPresentSource(f._swapChain);++f._admissionEpoch;f._preparedFrame.epoch=f._admissionEpoch;
 t=f.CapturePresentTicket(qualified);assert(!f.PublishPresentStatus(t,0,0,{2}));
}''','extracted current-present ticket / original HRESULT / context epoch')

def depth_state_boundary_fixture():
    source=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    start=source.index('                const auto listIdentity',source.index('    // Depth Invert'))
    end=source.index('\n            }',start)
    actual=source[start:end]
    unit=r"""#include <cassert>
#include <cstdint>
#include <initializer_list>
using Resource=int;
constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1;
namespace FrameLifecycle::Dx12 {
struct Book {bool admit=true;std::uint64_t Generation(std::uintptr_t){return 1;}
 bool KeepBatch(std::uintptr_t,std::uint64_t,std::initializer_list<int*>,std::initializer_list<int*>,std::initializer_list<int*>){return admit;}};
Book& Uses(){static Book book;return book;}
}
struct ResourceData {int source=1,output=2;int* copy=nullptr;int state=3;int* cmdList=nullptr;unsigned receipts=0;
 int* GetResource(){return copy?copy:&source;}void RecordCopyReceipt(int* list,std::uint64_t generation){assert(list==cmdList&&generation==1);++receipts;}};
struct DI {int output=9;unsigned transitions=0,dispatches=0;int failState=0;bool dispatch=true;
 int* Buffer(){return &output;}bool SetBufferState(int*,int){return ++transitions!=unsigned(failState);}
 bool Dispatch(int*,int*,int*){++dispatches;return dispatch;}};
bool Run(ResourceData& data,DI& di){int list=1;auto* cmdList=&list;auto* fResource=&data;auto* _depthInvert=&di;
@ACTUAL@
return true;}
int main(){
 for(int mode=0;mode<5;++mode){ResourceData data;DI di;FrameLifecycle::Dx12::Uses().admit=mode!=1;
  if(mode==2)di.failState=1;
  if(mode==3)di.dispatch=false;
  if(mode==4)di.failState=2;
  const bool result=Run(data,di);assert(result==(mode==0));
  assert(data.receipts==unsigned(mode==0));assert((data.copy!=nullptr)==(mode==0));
  assert(di.dispatches==unsigned(mode==0||mode==3||mode==4));
  assert(di.transitions==unsigned(mode==1?0:mode==2?1:2));
 }
}
""".replace('@ACTUAL@',actual)
    run(unit,'actual XeFG depth state admission / dispatch failure / restore failure / no receipt')

def forwarding_fixture():
    src=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text();entry=src.index('HRESULT FGHooks::FGPresent(');a=src.index('    auto* xefgOwner =',entry);b=src.index('    bool xefgPreparationRejected',a)
    owned=(ROOT/'OptiScaler/OwnedMutex.h').read_text().split('class OwnedMutex',1)[1]
    early=src[a:b]
    a=src.index('        const bool prepared = ',b)
    preparation=src[a:src.index('\n    }\n    else if (willPresent',a)]
    a=src.index('    const auto* hostGuideOwner = ',b)
    forward=src[a:src.index('\n\n    if (finalImage)',a)]
    prelude=r'''#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include "tests/fg_lifecycle_boundary103.h"
#include <atomic>
#include <cassert>
#include <cstdint>
#include <shared_mutex>
#include <thread>
#define LOG_WARN(...)
class OwnedMutex'''+owned+r'''
using UINT=unsigned;using HRESULT=std::int32_t;
constexpr UINT DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8;constexpr HRESULT S_OK=0;
namespace MenuOverlayDx{void DiscardFrameGenerationTiming(){}}
struct IDXGISwapChain{};using IDXGISwapChain1=IDXGISwapChain;struct DXGI_PRESENT_PARAMETERS{};
enum class FGOutput{XeFG,FSRFG,DLSSG};
enum class FGInput{Upscaler};enum class SwapchainInteropApi{None,Dx11wDx12};
namespace Util{bool IsDx9BridgeHost(){return false;}}
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=-14;
struct FG{OwnedMutex Mutex;bool prepared=false;int prepares=0;virtual ~FG()=default;bool Present(){++prepares;return prepared;}
struct Generation{uint64_t Get()const{assert(false);return 0;}}streamlineInputGeneration;};
using IFGFeature=FG;
// These cases run with XeFG selected. The bridge-only DLSSG path must stay idle.
struct DLSSG_Dx12:FG{bool HostGuidePresentSafe()const{assert(false);return false;}bool DanielPresentSafe()const{assert(false);return false;}bool PresentWithToken(void*){assert(false);return false;}};
struct XeFG_Dx12:FG{xefg::GenerationAccess access;auto GenerationAccess(){return &access;}auto Observation(){return &observation;} xefg::PresentObservation observation;bool PresentSafe(bool)const{return true;}struct PresentSource{std::uintptr_t owner=0;bool foreign=false;explicit operator bool()const{return owner!=0;}};xefg::NativePresentKey NativeKey(PresentSource s)const{return {this,s.owner,1,1};}xefg::NativePresentKey SdkPresentKey(IDXGISwapChain*)const{return {};}bool IsSdkPresentEntry(IDXGISwapChain*,const PresentSource&,const xefg::NativePresentKey&)const{return false;}bool sourceMatches=true;PresentSource QualifyPresentSource(IDXGISwapChain*){return {sourceMatches?1u:0u,!sourceMatches};}int suppress=0,skip=0;void SkipPresentAdmission(){++skip;}bool SuppressAdmission(){++suppress;return true;}};
struct State{bool isShuttingDown=false;FGInput activeFgInput=FGInput::Upscaler;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;FGOutput activeFgOutput=FGOutput::XeFG;FG* currentFG=nullptr;IDXGISwapChain* currentFGSwapchain=nullptr;struct SL{bool modern=false;int calls=0;void modernSkipPresent(XeFG_Dx12*){}bool modernRoute(){return modern;}bool modernPresent(XeFG_Dx12* f){++calls;return f->Present();}void modernDebugPresent(XeFG_Dx12*,IDXGISwapChain*,bool){}void modernEndPresent(XeFG_Dx12*,bool){}}slFGInputs;}state;
enum class DlssgSourceMatch{Foreign};
template<class Current> DlssgSourceMatch MatchDlssgSource(IDXGISwapChain*,IDXGISwapChain*,Current){assert(false);return DlssgSourceMatch::Foreign;}
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,const void* =nullptr,bool=true){assert(state.activeFgOutput==FGOutput::XeFG);return forward();}
struct Config{struct B{bool value_or_default(){return true;}}FGUseMutexForSwapchain;}cfg,*config=&cfg;
int presentCalls=0,present1Calls=0;UINT actualSync=0,actualFlags=0;HRESULT actualResult=-7;const DXGI_PRESENT_PARAMETERS* actualParams=nullptr;
HRESULT o_FGSCPresent(IDXGISwapChain*,UINT sync,UINT flags){++presentCalls;actualSync=sync;actualFlags=flags;return actualResult;}
HRESULT o_FGSCPresent1(IDXGISwapChain1*,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p){++present1Calls;actualSync=sync;actualFlags=flags;actualParams=p;return actualResult;}
HRESULT hook(IDXGISwapChain* This,UINT SyncInterval,UINT Flags,const DXGI_PRESENT_PARAMETERS* pPresentParameters){
 DLSSG_Dx12* bridgeDlssg=nullptr;void* localToken=nullptr;
'''
    body=early+'(void)guideLock;(void)frameLock;(void)nativeSourceLease;bool xefgPreparationRejected=false;[[maybe_unused]] bool finalImagePrepared=false;auto* fg=state.currentFG;'+preparation+'(void)xefgPreparationRejected;bool willPresent=true,finalImageOwned=true;bool nativeForwarded=false,fgFeatureActive=true;HRESULT result;'+forward+'\n    return result;\n}\n'
    run('#include <initializer_list>\n'+prelude+body+r'''int main(){
 IDXGISwapChain chain;DXGI_PRESENT_PARAMETERS params;static XeFG_Dx12 fg;state.currentFG=&fg;
 for(bool modern:{false,true})for(bool matched:{false,true})for(UINT flags:{0u,DXGI_PRESENT_TEST,DXGI_PRESENT_DO_NOT_WAIT})for(bool present1:{false,true}){
   state.slFGInputs.modern=modern;state.slFGInputs.calls=0;presentCalls=present1Calls=0;fg.suppress=fg.skip=fg.prepares=0;fg.sourceMatches=matched;
   assert(hook(&chain,3,flags,present1?&params:nullptr)==actualResult);
   assert(presentCalls+present1Calls==1);assert(present1Calls==int(present1));assert(actualSync==3&&actualFlags==flags);
   if(present1)assert(actualParams==&params);
   assert(fg.suppress==int(matched&&flags==0));assert(fg.skip==int(matched&&flags==DXGI_PRESENT_DO_NOT_WAIT));
   assert(fg.prepares==int(matched&&flags==0));assert(state.slFGInputs.calls==int(modern&&matched&&flags==0));
 }
}'''.replace('#include <cassert>','#include <cassert>'),'extracted Present / Present1 rejected preparation, TEST and nonblocking forwarding')

def baseline_reproductions():
    root=ROOT
    base='1e105face154df2d083f1b8ca88cef50317f34c7'
    s=subprocess.check_output(['git','show',base+':OptiScaler/framegen/xefg/XeFG_Dx12.cpp'],cwd=root,text=True)
    common='#include <cassert>\n#include <utility>\n#define LOG_WARN(...)\n#define LOG_DEBUG(...)\n'
    def check(name,code):
     with tempfile.TemporaryDirectory() as d:
      p=Path(d);(p/'t.cpp').write_text(common+code)
      subprocess.run(['g++','-std=c++20',str(p/'t.cpp'),'-o',str(p/'t')],check=True)
      r=subprocess.run([str(p/'t')],capture_output=True,text=True)
      assert r.returncode!=0,name+' not reproduced'
      print(name,'exit',r.returncode,r.stderr.strip())
    a=s.index("    // Potentially we don't need to restore");b=s.index('        SetResourceReady(type, fIndex);',a)
    check('current SDK unconditional reverse barrier', '''struct R{int state=1;void* cmdList=nullptr;void* resource=nullptr;};
constexpr int D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2;
int barriers=0;void ResourceBarrier(void*,void*,int,int){++barriers;}
int main(){R resource;auto* inputResource=&resource;
'''+s[a:b]+'''assert(barriers==0);}
''')
    a=s.index('    // This is mostly useful for cases');b=s.index('    if (type == FG_ResourceType::HudlessColor)',a)
    check('null transient lifetime promotion', '''enum class FG_ResourceValidity{UntilPresent,UntilPresentFromDispatch,ValidNow};
    struct R{void* cmdList=nullptr;FG_ResourceValidity validity=FG_ResourceValidity::ValidNow;};
    int main(){R resource;auto* inputResource=&resource;
    '''+s[a:b]+'''assert(resource.validity==FG_ResourceValidity::ValidNow);}\n''')
    a=s.index('    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())',s.index('bool XeFG_Dx12::Dispatch'));b=s.index('    // Cyberpunk seems',a)
    check('repeated reversed projection mutates near/far', '''#include <limits>
    struct F{bool value_or_default(){return true;}};struct Config{F FGXeFGDepthInverted;static Config* Instance(){static Config c;return &c;}};
    int main(){int fIndex=0;float _cameraNear[1]={.1f},_cameraFar[1]={1000.f};bool _infiniteDepth=false;
    '''+s[a:b]+'''assert(_cameraNear[0]==.1f&&_cameraFar[0]==1000.f);}\n''')
    # Copy exact generic selectors, as invoked independently by old XeFG Present/Dispatch.
    g=subprocess.check_output(['git','show',base+':OptiScaler/framegen/IFGFeature.cpp'],cwd=root,text=True)
    def fun(src,sig):
     a=src.index(sig);b=src.index('{',a);e=b+1;depth=1
     while depth:depth+=(src[e]=='{')-(src[e]=='}');e+=1
     return src[a:e]
    check('independent UI and dispatch slot selection', '''using UINT64=unsigned long long;
    #define BUFFER_COUNT 4
    namespace LegacyLatency{bool Running(){return false;}}
    enum class FG_ResourceType{Depth,Velocity,UIColor,HudlessColor};
    struct V{int value_or_default(){return 1;}};struct Config{V FGAllowedFrameAhead;static Config* Instance(){static Config c;return &c;}};
    struct State{int fgLastFrame=0;static State& Instance(){static State s;return s;}};
    struct IFGFeature{UINT64 _frameCount=6,_lastDispatchedFrame=4;int _lastFGFrame=0;int GetIndex(){return 2;}bool HasResource(FG_ResourceType t,int=2){return t==FG_ResourceType::Velocity;}int GetIndexWillBeDispatched();int GetDispatchIndex(UINT64&);};
    '''+fun(g,'int IFGFeature::GetIndexWillBeDispatched()')+fun(g,'int IFGFeature::GetDispatchIndex(')+'''int main(){IFGFeature f;auto ui=f.GetIndexWillBeDispatched();UINT64 serial=0;auto dispatch=f.GetDispatchIndex(serial);assert(ui==dispatch);}\n''')
    check('ignored original DXGI failure publishes positive snapshot', '''#include <atomic>
    namespace xefg{struct PresentTicket{};}
    using xefg_swapchain_result_t=int;constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
    struct xefg_swapchain_present_status_t{unsigned framesPresented;};
    struct XeFG_Dx12{struct Samples{bool Matches(const xefg::PresentTicket&){return true;}}_dynamicSamples;std::atomic<unsigned> _lastPresentedFrames{0};void PublishPresentStatus(const xefg::PresentTicket&,int,const xefg_swapchain_present_status_t&);};
    '''+fun(s,'void XeFG_Dx12::PublishPresentStatus(')+'''int main(){XeFG_Dx12 f;int originalResult=-1;f.PublishPresentStatus({},0,{2});assert(originalResult==0||f._lastPresentedFrames==0);}\n''')

if '--motion' in sys.argv:
    motion_constants_fixture()
    sys.exit(0)

if '--crop' in sys.argv:
    replacement_fixture(cropped=True)
    sys.exit(0)

if '--baseline' in sys.argv:
    baseline_reproductions()
    sys.exit(0)

legacy_barrier_regression()
caller_regression()
admission_state_fixture()
selection_fixture()
motion_constants_fixture()
deferred_optional_fixture()
replacement_fixture()
replacement_fixture(concurrent=True)
replacement_fixture(cropped=True)
ticket_fixture()
forwarding_fixture()
depth_state_boundary_fixture()
run((ROOT/'tests/xefg_frame_admission_140.cpp').read_text(),'production admission helpers')
