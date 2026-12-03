"""Replay extracted ANR lifecycle, frame selection, constants and bridge admission.

SDK, queue and D3D resource boundaries are modeled; no GPU or FPS result is implied.
The --repo option also permits a baseline checkout: real Deactivate/Activate run
and fail behaviorally (non-retained off and a ten-frame recovery warmup).
"""
from pathlib import Path
import argparse, contextlib, hashlib, json, subprocess, tempfile
parser=argparse.ArgumentParser(description="Replay production ANR lifecycle against modeled SDK/fence boundaries.")
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
parser.add_argument('--out',type=Path,help='Retain extracted fixture, compiler/run logs and hashed CPU evidence')
parser.add_argument('--format-review',action='store_true',help='Also run HUDless/native presentation boundary checks')
parser.add_argument('--hooks',type=Path,help='Integrated hook source for an isolated provider checkout')
a=parser.parse_args(); root=a.repo
p=root/'OptiScaler/framegen/dlssg'
common=(p/'DLSSG_Common.cpp').read_text();dx=(p/'DLSSG_Dx12.cpp').read_text()
baseline='void DLSSG_Dx12::PauseForMissingHostGuides()' not in dx
def fn(s,signature):
    i=s.index(signature); a=s.index('{',i); depth=0
    for j in range(a,len(s)):
        if s[j]=='{':depth+=1
        if s[j]=='}':
            depth-=1
            if depth==0:return s[i:j+1]
    raise AssertionError(signature)
out=r'''
#include <cassert>
#include <cstdint>
#include <algorithm>
#include <vector>
#include <cstdio>
#include <map>
#include <optional>
#include <memory>
#include <functional>
#include <thread>
#include <shared_mutex>
#include <utility>
#include <format>
#include <string>
#include <atomic>
#include <framegen/dlssg/GuideFormatState.h>
#include <framegen/StreamlineInputGeneration.h>
#if __has_include(<framegen/xefg/XeFGPresentObservation.h>)
#include <framegen/xefg/XeFGPresentObservation.h>
#endif
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
#include <framegen/nvngx/DanielEvaluationHealth.h>
#endif
#include "telemetry/FrameDropTrace.h"
#include "telemetry/LemmylevniMeasure.h"
namespace Drop=Lemmylevni::Telemetry::FrameDrop;
#define BUFFER_COUNT 4
#define LOG_DEBUG(...)
#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define LOG_TRACE(...)
#define LOG_FUNC()
#define FAILED(x) ((x)<0)
using UINT64=uint64_t;
using UINT=unsigned;using HWND=void*;
struct ID3D12Device {};
namespace DanielRuntime {void SetProviderStatus(const std::string&) {}}
#include <sl_dlss_g.h>
#include <sl_reflex.h>

#if __has_include(<framegen/dlssg/DanielOptionsCache.h>)
#include <framegen/dlssg/DanielOptionsCache.h>
#define LMV_OPTIONS_CACHE_S7 1
#endif
// Use the real SDK layout; only the token/SDK behavior is simulated.
struct TestFrameToken : sl::FrameToken { operator uint32_t() const override { return 1; } };
namespace sim{
uint32_t now=1000;int wait=0; bool failSet=false,failEnable=false,failRetain=false,failFree=false,failConstants=false,failReflex=false,failFullOff=false,failToken=false,failOffAfterEnable=false,failCleanup=false;
std::vector<sl::DLSSGOptions> calls;int frees=0, waits=0,reflex=0,shut=0,cleanup=0,released=0,destroyed=0;
bool sdkOn=false;int presents=0,outerCalls=0,fallbacks=0,acks=0;
Drop::Frame outerTrace;
Drop::Failure fallbackReason=Drop::Failure::None;
bool traceEnabled=true;
std::vector<char> events;std::function<void()> beforeEnable,beforeOptions,beforeReflex;
}
auto GetTickCount(){return sim::now;}
struct QueueIdle{
 void* queue;
 QueueIdle(void* q):queue(q){}
 void* Queue()const{return queue;}
 int Wait(int n){assert(n==50);++sim::waits;sim::events.push_back('W');return sim::wait;}
 int Poll(){++sim::waits;sim::events.push_back('W');return sim::wait;}
};
struct ScopedOptiScalerReflex{~ScopedOptiScalerReflex(){}};
namespace ReflexHooks{bool gameIsSendingMarkers(){return true;}}
struct StreamlineProxy{
static auto DLSSGSetOptions(){return +[](int,sl::DLSSGOptions o){if(o.mode!=sl::DLSSGMode::eOff&&sim::beforeEnable)sim::beforeEnable();sim::calls.push_back(o);sim::events.push_back(o.mode==sl::DLSSGMode::eOff?(int(o.flags)==8?'R':'O'):'N');
 bool fail=sim::failSet||(sim::failRetain&&int(o.flags)==8)||(sim::failFullOff&&o.mode==sl::DLSSGMode::eOff&&int(o.flags)==0)||(sim::failEnable&&o.mode!=sl::DLSSGMode::eOff);
 if(!fail){sim::sdkOn=o.mode!=sl::DLSSGMode::eOff;if(sim::sdkOn&&sim::failOffAfterEnable)sim::failRetain=true;}return fail?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}
static auto ReflexSetOptions(){return +[](sl::ReflexOptions){++sim::reflex;if(sim::beforeReflex)sim::beforeReflex();return sim::failReflex?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}
static bool IsD3D12Inited(){return true;} static auto FreeResources(){return +[](int,int){++sim::frees;sim::events.push_back('F');return sim::failFree?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}
static bool LoadStreamline(){return true;}
static auto GetNewFrameToken(){return +[](sl::FrameToken*& p,uint32_t*){static TestFrameToken t;p=sim::failToken?nullptr:&t;return sl::Result::eOk;};}
static auto SetConstants(){return +[](int,sl::FrameToken&,int){sim::events.push_back('C');return sim::failConstants?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}
static auto Shutdown(){return +[]{++sim::shut;};}
};
enum class FGInput{Upscaler};enum class FGOutput{DLSSG,XeFG};enum class SwapchainInteropApi{None,Dx11wDx12};
enum class FGNvngxReplacement{None,Custom,Daniel};
namespace Util{bool IsDx9BridgeHost(){return true;}double MillisecondsNow(){return sim::now;}}
struct DLSSG_Common;
struct State{
// The shared hook includes XeFG retirement, but these cases own only DLSSG.
// Keep that production call intact and fail if it reaches this unrelated owner.
struct SL {
template<class T>void modernSkipPresent(T*){assert(false && "DLSSG must not expire XeFG input");}
template<class T,class U>void modernDebugPresent(T*,U*,bool){assert(false && "DLSSG must not draw XeFG debug input");}
template<class T>void modernEndPresent(T*,bool){assert(false && "DLSSG must not publish XeFG consumption");}
} slFGInputs;
bool fgChanged=false,scChanged=false,isShuttingDown=false,clearCapturedHudlesses=false;void*currentFGSwapchain=this; DLSSG_Common* currentFG=nullptr;FGOutput activeFgOutput=FGOutput::DLSSG;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Custom;std::string activeFgNvngxCustom="Apex Neural Rendering FG";SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::Dx11wDx12;int fgLastFrame=0,dlssgDetectedInterpolationCount=0; FGInput activeFgInput=FGInput::Upscaler;static State& Instance(){static State s;return s;}};
template<class T>struct Opt{T x;T value_or_default(){return x;} void operator=(T b){x=b;}};
struct Config{bool enabled=true;Opt<unsigned> FGAllowedFrameAhead{4};Opt<int> FGDLSSGInterpolationCount{2},FGDLSSGFramerateTargetDMFG{144};Opt<bool>FGDLSSGForceDMFG{false},FGEnabled{true},FGUseMutexForSwapchain{false};int FGInterpolationCount(int i){if(sim::beforeOptions){auto cb=std::exchange(sim::beforeOptions,{});cb();}return i;}bool IsFGEnabled(){return enabled;}static Config*Instance(){static Config c;return &c;}};
struct FG_Constants{};
struct Hudfix_Dx11{static void ResetCounters(){}}; using Hudfix_Dx12=Hudfix_Dx11;
/* OWNED_MUTEX */
using DummyMutex=OwnedMutex;
namespace DanielSwapchainInterop {void RetryPending(void*){}}
struct DLSSG_Common{
virtual ~DLSSG_Common()=default;
bool IsActive();bool _waitingNewFrameData=false;bool _isActive=true;bool _supportsDMFG=true;int _framesToInterpolate=-1,_maxInterpolationCount=5,_viewport=0;
struct {int resets=0;void Reset(){++resets;}} _presentedRate;int clears=0;
void ClearTemporalCamera(){++clears;}
bool DisableInterpolation(bool);void SetOptions(bool);bool TrySetOptions(bool,uint64_t=0);
std::atomic<bool> _danielOffConfirmed{false};
std::atomic<bool> _optionsBusy{false};std::atomic<unsigned> _pendingDisable{0};
#ifdef LMV_OPTIONS_CACHE_S7
    DlssgOptions::DanielCache _danielOptionsCache;
#endif

GuideFormatState _guideFormat;
    virtual bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr);
bool DanielInterpolationBlocked()const;bool DanielPresentSafe()const;virtual bool PrepareDanielPresentation();
virtual void Deactivate();void PauseAfterError();void Activate();void UpdateTarget();UINT64 _frameCount=30,_targetFrame=0;
};
enum class FG_ResourceType{Depth,Velocity,HudlessColor,Distortion,UIColor};
enum class FG_ResourceValidity{ValidNow,UntilPresentFromDispatch};
struct Res{FG_ResourceValidity validity{};int frameIndex=0,width=2560,height=1440;};
namespace MenuOverlayDx{int CleanupRenderTarget(bool,void*){++sim::cleanup;return sim::failCleanup?-1:0;}}
namespace LegacyLatency{bool Running(){return false;}}
namespace Dx11DepthCrossing{bool bridge=true;bool BridgeHost(){return bridge;}}
struct Queue{unsigned refs=1;void AddRef(){++refs;}};
struct Fence{void Release(){++sim::released;}};
#define SAFE_RELEASE(p) do{if(p){p->Release();p=nullptr;}}while(0)
struct Probe{~Probe(){++sim::destroyed;}};
struct DLSSG_Dx12:DLSSG_Common {
StreamlineInputGeneration streamlineInputGeneration;DummyMutex _hudlessWrite;enum{DXGI_FORMAT_UNKNOWN=0};int _hudlessFormat=0;std::atomic<bool> _hudlessFormatPending{};
bool _previousDanielIdle=false;bool DeactivateForIdle(bool);
bool _guideHolding=false,_guideRetiring=false,_guideOffConfirmed=false,_guideHoldUsesPoll=false;
std::optional<QueueIdle> _guideRetireIdle;
/* GUIDE_PRESENT_PUBLICATION */
uint32_t _guideHoldSince=0,_guideFreeAttempt=0;
UINT64 _lastDispatchedFrame=29;
// This legacy lifecycle fixture observes input publication as an independent
// boundary; actual input leases/fences run in test_ifg_copy_consumers103.
struct InputUsesBoundary {
 std::optional<UINT64> prepared;
 void ClearPrepared(){prepared.reset();}
 void Prepared(UINT64 frame){prepared=frame;}
} _inputUses103;
UINT64 InputOwner103(UINT64 frame)const{return frame;}
DummyMutex Mutex;Queue ownedQueue;Queue* _gameCommandQueue=&ownedQueue;void *_swapChain=this,*_device=this;
 HWND _hwnd=this;bool ReleaseSwapchain(HWND);Fence* dlssgFence[4]{};std::unique_ptr<Probe> _renderUI,_hudlessCompare,_mvFlip,_depthFlip,_reproject;
 void ReleasePresentCommandLists(){++sim::released;}void ReleaseObjects();bool TryReleaseObjects(bool);void DestroyFGContext();bool TryDestroyFGContext();bool Shutdown();~DLSSG_Dx12();
std::map<FG_ResourceType,bool> _resourceReady[4];std::map<FG_ResourceType,Res> _frameResources[4];
std::optional<bool> _haveHudless;bool _noHudless[4]={true,true,true,true},_noDistortionField[4]={true,true,true,true};
FG_Constants _constants; bool HostGuidePresentSafe()const;bool GuideHoldExpired()const;void PauseForMissingHostGuides();void ReleaseGuideHold(bool);void Deactivate()override;void DeactivateUnderLock();
bool FreeForHostSwitch();bool FreeGuideResources();bool SuspendForHostSwitch();
 /* DERIVED_OPTIONS */
 bool CollectFormat(int);
 /* FORWARD_GUIDE */
bool IsPaused(){return _targetFrame!=0 && _frameCount<=_targetFrame;}


void CreateContext(ID3D12Device* d,FG_Constants&){_device=d;}void ReleaseResourceCopies(){++sim::released;}
int GetDispatchIndex(UINT64&);int _lastFGFrame=0;int GetIndex(){return _frameCount%4;}
 bool HasResource(FG_ResourceType t,int i){return _resourceReady[i].contains(t);}
bool IsUsingHudless(int){return false;}bool SetResource(Res*){return true;}
Res* GetResource(FG_ResourceType t,int i){return &_frameResources[i][t];}
bool SetConstants(int,UINT64 frameId,unsigned,unsigned,sl::FrameToken*& frameToken){int constData=0;
 /* CONSTANT_TAIL */
 }
void EvaluateState(ID3D12Device*,FG_Constants&);void EvaluateStateUnderLock(ID3D12Device*,FG_Constants&);bool Dispatch(sl::FrameToken*&);
};
'''
# Other lifecycle fixtures reuse only the literal above through compose().
# Keep these full-hook-only boundaries local to this executable.
out='#include "fg_lifecycle_boundary103.h"\nconstexpr int S_OK=0;\n'+out
generic=(root/'OptiScaler/framegen/IFGFeature.cpp').read_text()
owned_mutex=(root/'OptiScaler/OwnedMutex.h').read_text()
out=out.replace('/* OWNED_MUTEX */',owned_mutex[owned_mutex.index('class OwnedMutex'):])
if 'const DlssgOptions::IdleShutdown* idleShutdown' not in common:
    out = out.replace(',const DlssgOptions::IdleShutdown* = nullptr', '')
out=out.replace('/* CONSTANT_TAIL */',common[common.index('    uint32_t slFrameId ='):].rstrip()[:-1])
out+='\n'+fn(generic,'bool IFGFeature::IsActive()').replace('IFGFeature::','DLSSG_Common::')+'\n'
out+='\n'+fn(generic,'void IFGFeature::UpdateTarget()').replace('IFGFeature::','DLSSG_Common::')+'\n'
if baseline:
    out+='\n'+fn(common,'void DLSSG_Common::PauseAfterError(')+'\n'
    for sig in ['void DLSSG_Common::Deactivate(', 'void DLSSG_Common::Activate(']:
        out+='\n'+fn(common,sig)+'\n'
    out+=r'''
int main(){
 DLSSG_Dx12 f;
 // The bridge's missing-guide branch invokes this exact production Deactivate.
 f.Deactivate(); ++f._frameCount;f.Activate();
 bool retained=!sim::calls.empty()&&int(sim::calls.front().flags)==8;
 std::printf("baseline: retained_off=%d recovery_warmup=%llu\n",retained,
             (unsigned long long)(f._targetFrame-f._frameCount));
 if(!retained || f.IsPaused()){
   std::fprintf(stderr,"FAIL: short guide loss must retain off resources and recover without 10-frame warmup\n");return 1;
 }
}'''
else:
    if 'bool DLSSG_Common::ApplyOptions(' in common:
        out+='\n'+fn(common,'bool DLSSG_Common::ApplyOptions(')+'\n'
    if 'bool DLSSG_Common::PrepareDanielPresentation()' in common:
        for signature in ['bool DLSSG_Common::DanielInterpolationBlocked()',
                          'bool DLSSG_Common::DanielPresentSafe()',
                          'bool DLSSG_Common::PrepareDanielPresentation()']:
            out+='\n'+fn(common,signature)+'\n'
    for source,signs in [(common,['bool DLSSG_Common::DisableInterpolation(', 'void DLSSG_Common::Deactivate(', 'void DLSSG_Common::SetOptions(', 'bool DLSSG_Common::TrySetOptions(', 'void DLSSG_Common::Activate(', 'void DLSSG_Common::PauseAfterError(']),(dx,['bool DLSSG_Dx12::GuideHoldExpired(', 'bool DLSSG_Dx12::HostGuidePresentSafe(', 'void DLSSG_Dx12::PauseForMissingHostGuides(', 'void DLSSG_Dx12::ReleaseGuideHold(', 'void DLSSG_Dx12::Deactivate(', 'bool DLSSG_Dx12::SuspendForHostSwitch(', 'bool DLSSG_Dx12::FreeForHostSwitch(', 'void DLSSG_Dx12::EvaluateState(', 'bool DLSSG_Dx12::Dispatch(', 'void DLSSG_Dx12::ReleaseObjects(', 'void DLSSG_Dx12::DestroyFGContext(', 'bool DLSSG_Dx12::Shutdown(', 'bool DLSSG_Dx12::ReleaseSwapchain(', 'DLSSG_Dx12::~DLSSG_Dx12(' ])]:
        for sig in signs:out+='\n'+fn(source,sig)+'\n'
    for sig in ['bool DLSSG_Dx12::DeactivateForIdle(', 'bool DLSSG_Dx12::TryReleaseObjects(', 'bool DLSSG_Dx12::TryDestroyFGContext(', 'void DLSSG_Dx12::EvaluateStateUnderLock(']:
        if sig in dx:out+='\n'+fn(dx,sig)+'\n'
    for sig in ['void DLSSG_Dx12::DeactivateUnderLock(', 'bool DLSSG_Dx12::FreeGuideResources(']:
        if sig in dx:out+='\n'+fn(dx,sig)+'\n'
    if 'bool DLSSG_Dx12::ApplyOptions(' in dx:
        out=out.replace('/* DERIVED_OPTIONS */','bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr) override; bool PrepareDanielPresentation() override;')
        for sig in ['bool DLSSG_Dx12::ApplyOptions(', 'bool DLSSG_Dx12::PrepareDanielPresentation(']:
            out+='\n'+fn(dx,sig)+'\n'
    header=(p/'DLSSG_Dx12.h').read_text()
    if 'enum class GuidePresentState' in header:
        publication=header[header.index('    enum class GuidePresentState'):header.index('    uint32_t _guideHoldSince')]
        out=out.replace('/* GUIDE_PRESENT_PUBLICATION */',publication)
    if 'template<class Forward> HRESULT ForwardWithGuideSafety' in header:
        out=out.replace('/* FORWARD_GUIDE */', fn(header,'template<class Forward> HRESULT ForwardWithGuideSafety').replace('HRESULT','int').replace('DXGI_ERROR_WAS_STILL_DRAWING','static_cast<int>(0x887A000Au)'))
    out+='\n'+fn(generic,'int IFGFeature::GetDispatchIndex(').replace('IFGFeature::','DLSSG_Dx12::')+'\n'
    bridge=(root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
    offset=bridge.index('        const bool usable = ready ||')
    begin=bridge.index('            if (!usable)',offset)
    raw_setting=bridge.rfind('            const bool fgEnabled =',offset,begin)
    if raw_setting >= 0:begin=raw_setting
    end=bridge.index('            FG_Constants constants',begin)
    # Preserve the complete current missing-guide block. These lifecycle cases
    # own only DLSSG, so an unrelated XeFG admission/Present boundary must fail
    # if reached rather than supplying a replacement implementation.
    out=out.replace('struct Hudfix_Dx11{static void ResetCounters(){}};',
                    'struct Hudfix_Dx11{static void ResetCounters(){} static void PresentEnd(){std::abort();}};')
    out+='''
struct XeFG_Dx12 : DLSSG_Common {
    OwnedMutex Mutex;
    void SkipPresentAdmission(){std::abort();}
};
void MissingBridge(DLSSG_Dx12& f,bool dlssg=true,bool usable=false){
DLSSG_Common* _fg=&f;
const bool dx11HudfixPresent=false;
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=static_cast<int>(0x887A000Au);
const auto finishTrace=[](int,Drop::Failure){std::abort();};
'''+bridge[begin:end]+'}\n'
    native=(root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
    native_missing=fn(native,'    if (!usable && !cutOwner')
    out+='\nvoid MissingNative(DLSSG_Dx12& f,bool usable=false,bool dlssg=true){\n'
    out+='auto& state=State::Instance(); auto& config=*Config::Instance(); DLSSG_Common* fg=&f; const bool cutOwner=false,fgEnabled=config.FGEnabled.value_or_default();\n'
    out+=native_missing+'\n}\n'
    hooks=(root/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
    if a.hooks: hooks=a.hooks.read_text()
    forwarding=hooks.index('    const auto presentStart =')
    forwarding=hooks[hooks.index('\n',forwarding)+1:hooks.index('\n    if (finalImage)',forwarding)]
    out+=r'''
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=static_cast<int>(0x887A000Au);
using IDXGISwapChain1=int;using IDXGISwapChain=void;
constexpr unsigned DXGI_PRESENT_TEST=1;
std::function<void()> duringQualification;
std::function<uintptr_t(void*)> identity;
uintptr_t FGSwapchainIdentity(void* source){
    if(duringQualification){auto cb=std::exchange(duringQualification,{});cb();}
    return identity?identity(source):reinterpret_cast<uintptr_t>(source);
}
/* SOURCE_QUALIFIER */
std::function<void()> nativeCallback;
int Native(){++sim::presents;if(nativeCallback){auto cb=std::exchange(nativeCallback,{});cb();}return 0;}
int o_FGSCPresent(void*,unsigned,unsigned){return Native();}
int o_FGSCPresent1(void*,unsigned,unsigned,void*){return Native();}
#if __has_include(<framegen/xefg/XeFGPresentObservation.h>)
struct XeOff {
    xefg::GenerationAccess* GenerationAccess(){std::abort();}
    bool PresentSafe(bool)const{std::abort();}
    /* NATIVE_KEY */
};
#endif
int ProviderPresent(DLSSG_Dx12& f,bool present1=false,bool owned=true,void* source=nullptr){
#if __has_include(<framegen/xefg/XeFGPresentObservation.h>)
 XeOff* xefgOwner=nullptr; [[maybe_unused]] int xefgSource=0; bool finalImagePrepared=false;
#endif
 auto& state=State::Instance();state.currentFG=&f;state.currentFGSwapchain=&f;DLSSG_Common* fg=&f;
 // Lifecycle tracing is an external sink; no XeFG owner exists in these cases.
 const auto lifecycleRole=FrameLifecycle::PresentRole::Physical;
 const int frameMultiplier=1;auto* gameQueue=f._gameCommandQueue;const bool fgFeatureActive=f._isActive;
 [[maybe_unused]] const void* finalImageChain=state.currentFGSwapchain;
 bool willPresent=true,finalImageOwned=owned;int result=0;static int foreign;void* This=source?source:(owned?static_cast<void*>(&f):static_cast<void*>(&foreign));unsigned SyncInterval=0,Flags=0;
 void* pPresentParameters=present1?&f:nullptr;
'''+forwarding+'\nreturn result;}\n'
    if 'enum class DlssgSourceMatch' in hooks:
        qualifier=hooks[hooks.index('enum class DlssgSourceMatch'):hooks.index('// A proxy can call either hook')]
        out=out.replace('/* SOURCE_QUALIFIER */',qualifier.replace('IUnknown*','void*').replace('static HRESULT','static int'))
    if 'NativeForwardScope' in forwarding:
        out=out.replace('/* NATIVE_KEY */','xefg::NativePresentKey NativeKey(int) const{return {};}')
    start=bridge.index('    auto* anrGuideOwner =')
    outer=bridge[start:bridge.index('    Lemmylevni::FrameProvenance::Published.Present',start)]
    out+=r'''
struct OuterChain{DLSSG_Dx12& f;bool prepare;int Present(unsigned,unsigned){++sim::outerCalls;if(prepare){sl::FrameToken* token=nullptr;f.Dispatch(token);}return ProviderPresent(f);}};
int OuterPresent(DLSSG_Dx12& f,bool prepare=false){
 bool dlssg=true;DLSSG_Common* _fg=&f;OuterChain chain{f,prepare};auto* _fgSwapChain=&chain;unsigned SyncInterval=0,Flags=0;
 const bool traceEnabled=sim::traceEnabled;auto& trace=sim::outerTrace;
 // The one-shot logger is an external sink. Preserve its call-through and
 // the actual HostProgress wrapper in the extracted visible-present body.
 const bool anrTagsAcceptedThisFrame=false;
 const auto firstAnrCall=[](unsigned,const char*,bool,auto&& call){return call();};
 // Recovery is a separate boundary covered by test_bridge_recovery_162.py.
 // Preserve its non-presented result while observing the real hold branch's reason.
 auto presentReal=[](const char*,Drop::Failure reason){++sim::fallbacks;sim::fallbackReason=reason;return DXGI_ERROR_WAS_STILL_DRAWING;};
'''+outer+'\n++sim::acks;return result;}\n'
    out+=r'''
void Reset(){
 sim::now=1000;sim::wait=0;sim::failSet=sim::failEnable=sim::failRetain=sim::failFree=sim::failConstants=sim::failReflex=sim::failFullOff=sim::failToken=sim::failOffAfterEnable=sim::failCleanup=false;
 sim::beforeEnable=sim::beforeOptions=sim::beforeReflex={};sim::calls.clear();sim::events.clear();sim::presents=sim::outerCalls=sim::fallbacks=sim::acks=0;sim::frees=sim::waits=sim::reflex=sim::shut=sim::cleanup=sim::released=sim::destroyed=0;sim::sdkOn=true;
 sim::outerTrace={};sim::fallbackReason=Drop::Failure::None;sim::traceEnabled=true;
 State::Instance().swapchainInteropApi=SwapchainInteropApi::Dx11wDx12;State::Instance().fgChanged=false;State::Instance().isShuttingDown=false;*Config::Instance()=Config{};Dx11DepthCrossing::bridge=true;
 State::Instance().activeFgNvngx=FGNvngxReplacement::Custom;State::Instance().activeFgNvngxCustom="Apex Neural Rendering FG";
}
void Recover(DLSSG_Dx12& f){
 ++f._frameCount;FG_Constants c;ID3D12Device device;f.EvaluateState(&device,c);
 assert(f.IsActive()&&!f.IsPaused()&&f._lastDispatchedFrame==f._frameCount-1);
}
void Tags(DLSSG_Dx12& f){int i=f.GetIndex();f._resourceReady[i][FG_ResourceType::Depth]=f._resourceReady[i][FG_ResourceType::Velocity]=true;}
int NativeHoldCases(){
 sl::FrameToken* token=nullptr;
 int failures=0,checks=0;
 auto check=[&](bool ok,const char* why){++checks;if(!ok){++failures;std::fprintf(stderr,"FAIL native guide hold: %s\n",why);}};
 {Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  MissingNative(f);
  check(f._guideHolding&&!f.IsActive()&&!sim::sdkOn&&sim::calls.size()==1&&int(sim::calls[0].flags)==8,
        "F5 warm-up must retain disabled provider resources");
  if(f._guideHolding){
   ++sim::now;MissingNative(f);check(sim::calls.size()==1&&!sim::frees&&!sim::waits,"repeated warm-up stays bounded without a queue wait");
   Recover(f);check(!f.Dispatch(token)&&!sim::sdkOn,"missing current tags cannot resume");
   MissingNative(f);Recover(f);Tags(f);
   f._lastDispatchedFrame=f._frameCount-2;f._resourceReady[(f._frameCount-1)%4]=f._resourceReady[f.GetIndex()];
   check(!f.Dispatch(token)&&!sim::sdkOn,"an older tagged ring cannot resume the native source");
   MissingNative(f);Recover(f);Tags(f);
   check(f.Dispatch(token)&&sim::sdkOn&&!f._guideHolding&&!sim::frees,"exact current tags and constants resume without recreation");
   check(sim::events[sim::events.size()-2]=='C'&&sim::events.back()=='N',"current constants precede retained On");
  }
 }
 for(bool p1:{false,true}){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  sim::failSet=true;f.PauseForMissingHostGuides();
  check(sim::sdkOn&&!f.HostGuidePresentSafe(),"failed Off retains the unsafe state");
  check(ProviderPresent(f,p1)<0&&!sim::presents,"native Present/Present1 must not reach a provider whose Off failed");
  int alias=0;identity=[&](void* p){return p==&alias?reinterpret_cast<uintptr_t>(&f):reinterpret_cast<uintptr_t>(p);};
  check(ProviderPresent(f,p1,false,&alias)<0&&!sim::presents,"an alias of the owner must obey the same Off proof");
  int unknown=0;identity=[&](void* p){return p==&unknown?uintptr_t(0):reinterpret_cast<uintptr_t>(p);};
  check(ProviderPresent(f,p1,false,&unknown)<0&&!sim::presents,"unknown source identity cannot bypass failed Off");
  identity={};int foreign=0;const int before=sim::presents;
  check(ProviderPresent(f,p1,false,&foreign)==0&&sim::presents==before+1,"identified foreign native source remains independent");
 }
 for(bool p1:{false,true}){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  f.PauseForMissingHostGuides();Recover(f);Tags(f);bool visited=false;
  sim::beforeOptions=[&]{visited=true;check(ProviderPresent(f,p1)<0&&!sim::presents,
      "native forwarding must not enter the current-frame rearm transaction before On is acknowledged");};
  check(f.Dispatch(token)&&visited&&sim::sdkOn,"retained recovery completes after its guarded option boundary");
 }
 {Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  f.PauseForMissingHostGuides();Recover(f);Tags(f);
  std::atomic<bool> entered=false,leave=false;int nativeResult=-1;
  std::thread native([&]{nativeResult=f.ForwardWithGuideSafety([&]{entered.store(true);while(!leave.load())std::this_thread::yield();return 17;});});
  while(!entered.load())std::this_thread::yield();
  const auto before=sim::calls.size();
  const bool resumed=f.Dispatch(token);
  check(!resumed&&!sim::sdkOn&&sim::calls.size()==before&&f._guideHolding,
        "epoch-zero rearm cannot enter SDK On while another admitted native Present is in flight");
  leave.store(true);native.join();
  check(nativeResult==17,"an already admitted native callback keeps its exact return value");
  if(f._guideHolding){
   Recover(f);Tags(f);
   check(f.Dispatch(token)&&sim::sdkOn&&!f._guideHolding,"fresh current frame resumes after the native reader leaves");
  }
 }
 {Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  f.ForwardWithGuideSafety([&]{
   MissingNative(f);
   check(f._guideHolding&&!f.IsActive()&&sim::calls.empty()&&!f.HostGuidePresentSafe(),
         "first missing guides must not reenter SDK Off from an admitted native callback");
   return 0;
  });
  Recover(f);Tags(f);
  check(f.Dispatch(token)&&sim::sdkOn&&!f._guideHolding&&!sim::frees,
        "deferred first Off completes on the next current input without a warmup or recreation");
 }
 for(int operation=0;operation<3;++operation){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;MissingNative(f);
  const auto before=sim::calls.size();bool refused=false;
  f.ForwardWithGuideSafety([&]{
   if(operation==0){sim::now+=2000;MissingNative(f);refused=f._guideHolding;}
   if(operation==1)refused=!f.FreeForHostSwitch();
   if(operation==2)refused=!f.SuspendForHostSwitch();
   check(refused&&sim::calls.size()==before&&!sim::frees&&!sim::waits,
         "expiry, free and host switch must defer without a wait or SDK call while native Present is in flight");
   return 0;
  });
  sim::now+=250;f.ReleaseGuideHold(true);
  check(!f._guideHolding&&sim::frees==1,"retirement remains possible after the admitted native callback returns");
 }
 for(bool release:{false,true}){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  f.ForwardWithGuideSafety([&]{
   f.Deactivate();
   check(sim::calls.empty()&&sim::sdkOn&&f._pendingDisable.load()==2&&!f.DanielPresentSafe(),
         "non-held Deactivate defers full Off while a native Present is active");
   return 0;
  });
  if(release){
   sim::failFullOff=true;
   check(!f.ReleaseSwapchain(f._hwnd)&&!sim::released,
         "ANR teardown cannot release copies while deferred full Off is unacknowledged");
   sim::failFullOff=false;
   check(f.ReleaseSwapchain(f._hwnd)&&!sim::sdkOn&&f._pendingDisable.load()==0&&sim::released,
         "ANR teardown retries the deferred full Off before releasing copies");
  }else{
   f.Deactivate();
   check(!sim::sdkOn&&f._pendingDisable.load()==0&&sim::calls.size()==1,
         "non-held Deactivate applies its deferred request after native Present returns");
  }
 }
 for(int operation=0;operation<5;++operation){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  State::Instance().currentFG=&f;State::Instance().currentFGSwapchain=&f;
  f.ForwardWithGuideSafety([&]{
   if(operation!=3)f.Deactivate();
   bool accepted=false;
   std::thread writer([&]{
    OwnedLockGuard owner(f.Mutex,2);
    if(operation==0)accepted=ForwardDlssgDisplay(&f,[]{return 17;},nullptr,true)==17;
    if(operation==1||operation==3){
     if(operation==3)sim::beforeOptions=[&]{f.Deactivate();};
     Tags(f);accepted=f.Dispatch(token);
    }
    if(operation==2){Config::Instance()->enabled=false;FG_Constants constants;ID3D12Device device;f.EvaluateStateUnderLock(&device,constants);}
    if(operation==4)accepted=static_cast<DLSSG_Common&>(f).PrepareDanielPresentation();
   });writer.join();
   check(!accepted&&sim::calls.empty()&&sim::sdkOn&&!sim::released&&f._pendingDisable.load()==2,
         "deferred Off cannot flush or release copies through retry, Dispatch, base Prepare or disabled evaluation during native Present");
   return 0;
  });
  check(f.PrepareDanielPresentation()&&!sim::sdkOn&&f._pendingDisable.load()==0,
        "deferred Off still drains after the native reader returns");
 }
 {Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  bool accepted=false;
  f.ForwardWithGuideSafety([&]{std::thread writer([&]{OwnedLockGuard owner(f.Mutex,2);Tags(f);accepted=f.Dispatch(token);});writer.join();return 0;});
  check(accepted&&sim::sdkOn&&sim::calls.size()==1&&sim::calls.back().mode!=sl::DLSSGMode::eOff,
        "healthy already-On options update remains permitted during an overlapping native Present");
 }
 for(bool p1:{false,true}){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  f.PauseForMissingHostGuides();Recover(f);Tags(f);sim::failReflex=true;sim::failOffAfterEnable=true;
  check(!f.Dispatch(token)&&sim::sdkOn&&!f.HostGuidePresentSafe(),"failed recovery must revoke safe-Off evidence");
  check(ProviderPresent(f,p1)<0&&!sim::presents,"native failed-On/Reflex recovery cannot forward Present");
 }
 for(bool sameThread:{false,true})for(int operation=0;operation<6;++operation){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;
  MissingNative(f);Recover(f);Tags(f);
  bool entered=false,refused=false,unchanged=false;
  const auto before=sim::calls.size();
  sim::beforeOptions=[&]{
   const auto attempt=[&]{
    entered=true;
    if(operation==0)refused=!f.ReleaseSwapchain(f._hwnd);
    if(operation==1)refused=!f.SuspendForHostSwitch();
    if(operation==2)refused=!f.FreeForHostSwitch();
    if(operation==3){f.Deactivate();refused=true;}
    if(operation==4)refused=!f.Shutdown();
    if(operation==5)refused=!f.TryDestroyFGContext();
    unchanged=sim::calls.size()==before&&!sim::frees&&!sim::released&&!sim::waits&&
              f._guideHolding&&!f._guideRetiring&&f._isActive;
   };
   if(sameThread)attempt();else{std::thread other(attempt);other.join();}
  };
  f.Mutex.lock(2);
  const bool resumed=f.Dispatch(token);
  check(f.Mutex.getOwner()==2&&f.Mutex.isOwnedByCurrentThread(),"public retirement rejection preserves the outer FG lease");
  f.Mutex.unlockThis(2);
  check(entered&&refused&&unchanged,"foreign and same-thread public lifecycle reentry cannot retire the current rearm owner");
  if(operation==3)
   check(!resumed&&!sim::sdkOn&&!f._guideHolding&&sim::frees==1&&f.Mutex.getOwner()==0,
         "a reentrant void Deactivate retains its pending Off and prevents outer On");
  else
   check(resumed&&sim::sdkOn&&!f._guideHolding&&!sim::frees&&!sim::released&&f.Mutex.getOwner()==0,
         "public retirement rejection preserves current-frame On and releases its caller lease");
 }
 for(int ending=0;ending<4;++ending){
  Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;MissingNative(f);
  if(!f._guideHolding)continue;
  if(ending==0){sim::now+=1999;MissingNative(f);check(!sim::frees&&!sim::waits,"native warm-up preserves the existing 2000ms budget");++sim::now;}
  if(ending==1){Config::Instance()->FGEnabled=false;Config::Instance()->enabled=false;}
  if(ending==2)State::Instance().fgChanged=true;
  if(ending==3)State::Instance().isShuttingDown=true;
  MissingNative(f);check(!f._guideHolding&&!f.IsActive()&&sim::frees==1,"expiry, explicit Off, switch and shutdown retire held resources");
 }
 {Reset();State::Instance().swapchainInteropApi=SwapchainInteropApi::None;DLSSG_Dx12 f;MissingNative(f);
  if(f._guideHolding){sim::wait=-1;check(!f.TryReleaseObjects(false)&&f._guideHolding&&!sim::released,"resize cannot release an unconfirmed held queue");
   sim::wait=0;check(f.TryReleaseObjects(false)&&!f._guideHolding&&sim::released,"resize can retire after its queue completes");}
 }
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
 {Reset();State::Instance().activeFgNvngx=FGNvngxReplacement::Daniel;DLSSG_Dx12 f;
  DanielEvaluationHealth::Observe(NVSDK_NGX_Result_FAIL_PlatformError);
  check(!f.HostGuidePresentSafe(),"terminal Daniel still requires acknowledged Off at direct host admission");
 }
#endif
 std::printf("Native transient guide hold: %d checks, %d failures; CPU lifecycle, not a GPU/FPS result\n",checks,failures);
 return failures?1:0;
}
int main(){
 sl::FrameToken* token=nullptr;
 if(NativeHoldCases())return 1;
 {Reset();DLSSG_Dx12 f;MissingBridge(f);assert(!f.IsActive()&&f._guideHolding&&!sim::sdkOn&&sim::calls.size()==1&&int(sim::calls.back().flags)==8);
  ++sim::now;f._waitingNewFrameData=true;MissingBridge(f);assert(!f.IsActive()&&sim::calls.size()==1&&!sim::frees);
  f._frameCount+=3;Recover(f);assert(!f.Dispatch(token)&&!sim::sdkOn); // No current tags.
  MissingBridge(f);Recover(f);f._resourceReady[f.GetIndex()][FG_ResourceType::Depth]=true;
  assert(!f.Dispatch(token)&&!sim::sdkOn); // One mandatory tag is insufficient.
  MissingBridge(f);Recover(f);Tags(f);
  Config::Instance()->FGDLSSGInterpolationCount=3;Config::Instance()->FGDLSSGForceDMFG=true;
  assert(f.Dispatch(token)&&token&&sim::sdkOn&&!f._guideHolding&&!sim::frees);
  assert(sim::calls.back().mode==sl::DLSSGMode::eDynamic&&sim::calls.back().numFramesToGenerate==3&&sim::calls.back().dynamicTargetFrameRate==144);
  assert(sim::events[sim::events.size()-2]=='C'&&sim::events.back()=='N');
 }
 for(bool tokenError:{false,true}){Reset();DLSSG_Dx12 f;MissingBridge(f);Recover(f);Tags(f);
  sim::failConstants=!tokenError;sim::failToken=tokenError;
  assert(!f.Dispatch(token)&&!sim::sdkOn&&!f.IsActive()&&State::Instance().fgChanged);
  for(auto o:sim::calls)assert(o.mode==sl::DLSSGMode::eOff);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);Recover(f);Tags(f);
  // A stale eligible slot cannot reopen the SDK during recovery.
  f._lastDispatchedFrame=f._frameCount-2;f._resourceReady[(f._frameCount-1)%4]=f._resourceReady[f.GetIndex()];
  assert(!f.Dispatch(token)&&!sim::sdkOn);
  ++f._frameCount;Recover(f); // No outer missing-guide call between recovery attempts.
  assert(!f.Dispatch(token)&&!sim::sdkOn);Tags(f);f._lastDispatchedFrame=f._frameCount-1;
  assert(f.Dispatch(token)&&sim::sdkOn);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);sim::now+=1999;MissingBridge(f);assert(!sim::frees&&!sim::waits);
  ++sim::now;sim::wait=-1;MissingBridge(f);assert(!sim::frees&&sim::waits==1&&f._guideHolding);
  assert(sim::events.back()=='W'&&sim::events[sim::events.size()-2]=='R'); // Retained until fence proof.
  sim::now+=249;MissingBridge(f);assert(sim::waits==1);
  ++sim::now;sim::wait=0;sim::failFree=true;MissingBridge(f);assert(sim::frees==1&&f._guideHolding);
  sim::failFree=false;sim::now+=250;MissingBridge(f);assert(sim::frees==2&&!f._guideHolding);
  auto n=sim::events.size();assert(sim::events[n-4]=='R'&&sim::events[n-3]=='W'&&sim::events[n-2]=='O'&&sim::events[n-1]=='F');
 }
 for(int failure=0;failure<3;++failure){Reset();DLSSG_Dx12 f;MissingBridge(f);
  sim::failRetain=failure==0;sim::failFullOff=failure==1;f._gameCommandQueue=failure==2?nullptr:&f.ownedQueue;
  sim::now+=2000;MissingBridge(f);assert(f._guideHolding&&!f.IsActive()&&!sim::frees);
  sim::failRetain=sim::failFullOff=false;f._gameCommandQueue=&f.ownedQueue;sim::now+=250;MissingBridge(f);assert(!f._guideHolding&&sim::frees==1);
 }
 for(bool reflex:{false,true}){Reset();DLSSG_Dx12 f;MissingBridge(f);Recover(f);Tags(f);
  sim::failEnable=!reflex;sim::failReflex=reflex;
  assert(!f.Dispatch(token)&&!f.IsActive()&&!sim::sdkOn&&!f._guideHolding&&sim::frees==1);
 }
 {Reset();DLSSG_Dx12 f;sim::failSet=true;MissingBridge(f);assert(!f.IsActive()&&f._guideHolding&&!sim::frees);
  sim::failSet=false;sim::now+=250;MissingBridge(f);assert(!sim::sdkOn&&!f._guideHolding&&sim::frees==1);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);Config::Instance()->enabled=false;Config::Instance()->FGEnabled=false;
  MissingBridge(f);assert(!f.IsActive()&&!f._guideHolding&&sim::frees==1); // Explicit off retires immediately.
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);sim::failRetain=true;assert(!f.SuspendForHostSwitch()&&f._guideHolding);
  sim::failRetain=false;assert(f.SuspendForHostSwitch()&&int(sim::calls.back().flags)==8);
  sim::failFree=true;assert(!f.FreeForHostSwitch()&&f._guideHolding);
  sim::failFree=false;assert(f.FreeForHostSwitch()&&!f._guideHolding); // Caller supplies its multi-queue fence.
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);sim::wait=-1;State::Instance().isShuttingDown=true;
  assert(!f.Shutdown()&&f._guideHolding&&!sim::frees&&!sim::cleanup&&!sim::released&&!sim::shut);
  f.ReleaseObjects();assert(!sim::released);
  assert(!f.ReleaseSwapchain(nullptr)&&!f.ReleaseSwapchain(f._hwnd)&&!sim::released);
  sim::wait=0;assert(f.Shutdown()&&!f._guideHolding&&sim::frees==1&&sim::shut==1&&sim::released);
 }
 for(uint32_t start:{0u,1000u}){Reset();sim::now=start;auto* f=new DLSSG_Dx12;f->_renderUI=std::make_unique<Probe>();MissingBridge(*f);
  Queue queue;f->_gameCommandQueue=&queue;sim::wait=-1;delete f;
  assert(!sim::frees&&!sim::released&&!sim::destroyed&&queue.refs==2); // Destructor quarantines unproven owners.
 }
 for(uint32_t start:{0u,0xfffffff0u}){Reset();DLSSG_Dx12 f;sim::now=start;MissingBridge(f);
  sim::now=start+1999;assert(!f.GuideHoldExpired());sim::now=start+2000;assert(f.GuideHoldExpired());MissingBridge(f);assert(!f._guideHolding&&sim::frees==1);
 }
 for(bool native:{false,true}){Reset();DLSSG_Dx12 f;Dx11DepthCrossing::bridge=native;MissingBridge(f,false);
  assert(!f._guideHolding&&!f.IsActive()&&int(sim::calls.back().flags)==0); // Non-ANR path remains ordinary off.
 }
 for(bool p1:{false,true}){Reset();DLSSG_Dx12 f;sim::failSet=true;MissingBridge(f);assert(sim::sdkOn);
  assert(ProviderPresent(f,p1)<0&&!sim::presents); // Failed off must not reach an SDK still on.
 }
 for(bool p1:{false,true}){Reset();DLSSG_Dx12 f;MissingBridge(f);Recover(f);Tags(f);
  assert(f.HostGuidePresentSafe());sim::beforeEnable=[&]{assert(!f.HostGuidePresentSafe());};sim::failReflex=true;sim::failOffAfterEnable=true;
  assert(!f.Dispatch(token)&&sim::sdkOn&&!f.HostGuidePresentSafe());
  assert(ProviderPresent(f,p1)<0&&!sim::presents); // Failure discovered inside the hook cannot reach either provider Present.
  sim::failRetain=sim::failReflex=false;sim::now+=250;MissingBridge(f);
  assert(!sim::sdkOn&&f.HostGuidePresentSafe()&&ProviderPresent(f,p1)==0&&sim::presents==1);
 }
 {Reset();DLSSG_Dx12 f;sim::failSet=true;MissingBridge(f);
  assert(OuterPresent(f)==DXGI_ERROR_WAS_STILL_DRAWING&&sim::fallbacks==1&&!sim::presents&&!sim::outerCalls&&!sim::acks);
  assert(sim::fallbackReason==Drop::Failure::GuideSuspension&&!sim::outerTrace.visibleResultKnown);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);Recover(f);Tags(f);sim::failReflex=true;sim::failOffAfterEnable=true;
  assert(OuterPresent(f,true)==DXGI_ERROR_WAS_STILL_DRAWING&&sim::fallbacks==1&&sim::outerCalls==1&&!sim::presents&&!sim::acks);
  assert(sim::fallbackReason==Drop::Failure::GuideSuspension&&sim::outerTrace.visibleResultKnown&&
         sim::outerTrace.visibleResult==DXGI_ERROR_WAS_STILL_DRAWING);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f); // A proven retained off permits a real-only provider present.
  assert(OuterPresent(f)==0&&sim::presents==1&&!sim::fallbacks&&sim::acks==1);
  assert(sim::outerTrace.visibleResultKnown&&sim::outerTrace.visibleResult==0&&sim::outerTrace.visiblePresentMs==0);
 }
 {Reset();DLSSG_Dx12 f;MissingBridge(f);sim::traceEnabled=false;
  assert(OuterPresent(f)==0&&sim::presents==1&&!sim::fallbacks&&sim::acks==1);
  assert(!sim::outerTrace.visibleResultKnown&&sim::outerTrace.visiblePresentMs<0);
 }
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
 {Reset();DLSSG_Dx12 f;State::Instance().activeFgNvngx=FGNvngxReplacement::Daniel;
  f._guideHolding=true;f._guideOffConfirmed=false;f._guideHoldSince=sim::now;f._waitingNewFrameData=true;
  /* PUBLISH_FAILED_OFF_FIXTURE */
  DanielEvaluationHealth::Observe(NVSDK_NGX_Result_FAIL_PlatformError);
  FG_Constants constants;ID3D12Device device;
  f.EvaluateState(&device,constants);
  assert(!f._isActive&&!f._waitingNewFrameData&&f.DanielPresentSafe()&&f.HostGuidePresentSafe());
  assert(!sim::calls.empty()&&sim::calls.back().mode==sl::DLSSGMode::eOff&&int(sim::calls.back().flags)==8);
  // Source copy precedes this exact extracted outer/inner Present path. Inactive
  // Daniel must still allow its proven real-only presenter to accept the frame.
  assert(OuterPresent(f)==0&&sim::presents==1&&sim::acks==1);
 }
#endif
 puts("PASS: production retained off, exact-current tags/constants/token recovery, no warmup, multiplier/target, 2000ms expiry, 250ms retry, fence completion, all SDK failures, explicit off, provider switch, shutdown/destructor quarantine, tick wrap, bridge scope, failed-off Present/Present1 admission and hidden fallback");
}
'''
if 'uint64_t dispatchEpoch' not in common:
    out=out.replace('sl::DLSSGOptions&,bool,uint64_t=0','sl::DLSSGOptions&,bool').replace('TrySetOptions(bool,uint64_t=0)','TrySetOptions(bool)')
if not baseline and 'enum class GuidePresentState' in header:
    out=out.replace('/* PUBLISH_FAILED_OFF_FIXTURE */','f._guidePresentState.store(DLSSG_Dx12::GuidePresentState::NeedsOff);')
if not baseline and (a.format_review or 'ForwardWithGuideSafety(' in hooks):
    branch=fn(dx,'if (_hudlessFormat != DXGI_FORMAT_UNKNOWN && _hudlessFormat != hudlessFormat)')
    out+='\nbool DLSSG_Dx12::CollectFormat(int hudlessFormat){ _hudlessFormat=28;'+branch+' return true;}\n'
    driver=Path(__file__).with_name('fg_format_present_22.cpp.in').read_text()
    driver=driver.replace(' EPOCH_ARG',',epoch' if 'uint64_t dispatchEpoch' in common else '')
    nested='if (state.activeFgOutput == FGOutput::DLSSG && !(flags & DXGI_PRESENT_TEST))'
    nested_body=fn(hooks,nested) if nested in hooks else ''
    if 'GuideFormatState::NativeMask inheritedGuide;' in hooks:
        nested_body='GuideFormatState::NativeMask inheritedGuide;\n'+nested_body
    if 'return ForwardDlssgDisplay(source, forwardNative,' in nested_body:
        # DLSSG-only route: retain the new real native-forward adapter without
        # modeling a XeFG SDK entry or its lifecycle admission in this suite.
        nested_body='const auto role=FrameLifecycle::PresentRole::Physical;\n'+fn(hooks,'const auto forwardNative = [&]')+';\n'+nested_body
    out+=r'''
template<class Forward> int Nested(DLSSG_Dx12& f,void* source,unsigned flags,Forward original){
    auto forward=[&](auto...){return original();};
    struct { FGOutput activeFgOutput; DLSSG_Common* currentFG; void* currentFGSwapchain; } state {FGOutput::DLSSG,&f,&f};
'''+nested_body+'\nreturn forward();}\n'
    probe='if ((Flags & DXGI_PRESENT_TEST) != 0)'
    probe_body=fn(hooks,probe) if probe in hooks else ''
    passthrough=fn(hooks,'if (passthrough)') if 'if (passthrough)' in hooks else ''
    early='if (state.activeFgOutput == FGOutput::DLSSG)'
    early_body=fn(passthrough,early) if early in passthrough else ''
    original_forward=fn(hooks,'const auto forwardOriginal = [&]()')+';' if 'const auto forwardOriginal = [&]()' in hooks else ''
    out+=r'''
int ShutdownPresent(DLSSG_Dx12& f,void* This,bool p1,bool probe=false){
    auto& state=State::Instance();state.currentFG=&f;state.currentFGSwapchain=&f;
    unsigned SyncInterval=0,Flags=probe?DXGI_PRESENT_TEST:0;
    void* pPresentParameters=p1?&f:nullptr;
    const auto lifecycleRole=FrameLifecycle::PresentRole::Physical;
'''+original_forward+'\n'+probe_body+'\n'+early_body+r'''
    if(!pPresentParameters)return o_FGSCPresent(This,SyncInterval,Flags);
    return o_FGSCPresent1(This,SyncInterval,Flags,pPresentParameters);
}
'''
    driver=driver.replace('NESTED_CHECKS',r'''
        f.CollectFormat(24);
        verify(Nested(f,&f,0,[]{return 17;})==DXGI_ERROR_WAS_STILL_DRAWING,
               "nested preparation callback cannot bypass pending Off");
        verify(Nested(f,&f,DXGI_PRESENT_TEST,[]{return 17;})==17,"nested TEST retains native result");
        int foreign=0;
        verify(Nested(f,&foreign,0,[]{return 18;})==18,"identified foreign nested call forwards");
        f.PrepareDanielPresentation();
        f.Deactivate();
        nativeCallback=[&] {
            f.CollectFormat(24);
            verify(Nested(f,&f,0,[]{return 19;})==19,"admitted owner's native continuation completes");
            auto grandchild=[&]{return Nested(f,&f,0,[]{return 20;});};
            int duringQI=0;
            duringQualification=[&]{duringQI=grandchild();};
            Nested(f,&foreign,0,[]{return 0;});
            verify(duringQI==DXGI_ERROR_WAS_STILL_DRAWING,
                   "COM qualification callback cannot lend the grandparent receipt");
            verify(Nested(f,&foreign,0,grandchild)==DXGI_ERROR_WAS_STILL_DRAWING,
                   "foreign nested callback cannot lend the grandparent receipt");
            verify(Nested(f,&f,DXGI_PRESENT_TEST,grandchild)==DXGI_ERROR_WAS_STILL_DRAWING,
                   "TEST nested callback cannot lend the grandparent receipt");
            f.streamlineInputGeneration.Renew();
            verify(grandchild()==DXGI_ERROR_WAS_STILL_DRAWING,
                   "recreated context cannot inherit a former native continuation");
        };
        verify(ProviderPresent(f,p1)==0,"native continuation returns outer result");
        verify(Nested(f,&f,0,[]{return 17;})==DXGI_ERROR_WAS_STILL_DRAWING,
               "continuation receipt expires as native call returns");
    ''')
    # Preserve a distinct behavioral red mode against the pre-fix source.
    out=out.replace('int main(){\n sl::FrameToken* token','int GuideHoldCases(){\n sl::FrameToken* token')
    out=out.replace('and hidden fallback");','and hidden fallback"); return 0;')
    out+=driver+'\nint main(){FormatPresentation();if(failures)return 1;return GuideHoldCases();}\n'
if baseline:
    out=out.replace('void Deactivate()override;', '').replace('~DLSSG_Dx12();','~DLSSG_Dx12()=default;')
if a.out:
    a.out.mkdir(parents=True,exist_ok=True)
context=contextlib.nullcontext(str(a.out.resolve())) if a.out else tempfile.TemporaryDirectory(prefix='anr-guide-hold-')
with context as tmp:
    destination=Path(tmp);source=destination/'fixture.cpp';binary=source.with_suffix('')
    source.write_text(out)
    # Trace types are fixture support; an old --repo baseline need not contain
    # the new recorder header to exercise its original lifecycle behavior.
    fixture_root=Path(__file__).resolve().parents[1]
    command=['c++','-std=c++20','-O1','-Wall','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(fixture_root/'OptiScaler'),'-I',str(fixture_root/'tests'),'-I',str(fixture_root/'external/streamline'),'-I',str(fixture_root/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
    command[1:1]=['-include',str(fixture_root/'OptiScaler/diagnostics/HostProgress.h')]
    if a.hooks: command[1:1]=['-I',str(a.hooks.resolve().parents[1])]
    compile_result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    run_result=subprocess.run([str(binary)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) if compile_result.returncode==0 else None
    print(compile_result.stdout,end='')
    if run_result:print(run_result.stdout,end='')
    result=compile_result.returncode or (run_result.returncode if run_result else 1)
    if a.out:
        (destination/'compile.log').write_text(compile_result.stdout)
        (destination/'run.log').write_text(run_result.stdout if run_result else 'Not run: compile failed.\n')
        production=['OptiScaler/framegen/dlssg/DLSSG_Common.cpp','OptiScaler/framegen/dlssg/DLSSG_Common.h',
                    'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp','OptiScaler/framegen/dlssg/DLSSG_Dx12.h',
                    'OptiScaler/framegen/IFGFeature.cpp','OptiScaler/with_dx12/dx11_with_dx12_sc.cpp','OptiScaler/hooks/FG_Hooks.cpp',
                    'OptiScaler/menu/menu_overlay_dx.cpp','OptiScaler/framegen/dlssg/GuideFormatState.h']
        evidence=dict(passed=result==0,baseline=baseline,compile_exit=compile_result.returncode,
                      run_exit=run_result.returncode if run_result else None,
                      scope='Extracted production CPU lifecycle with modeled SDK/queue/resource boundaries; no GPU or FPS validation.',
                      gpu_executed=False,fps_gain_verified=False,compile_command=command,
                      production_sha256={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in production},
                      fixture_support_sha256={name:hashlib.sha256((fixture_root/name).read_bytes()).hexdigest() for name in
                          ['OptiScaler/telemetry/FrameDropTrace.h','OptiScaler/telemetry/GpuTimingPlan.h',
                           'tests/fg_lifecycle_boundary103.h']},
                      fixture_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        if a.hooks:
            evidence['production_sha256']['OptiScaler/hooks/FG_Hooks.cpp']=hashlib.sha256(a.hooks.read_bytes()).hexdigest()
        (destination/'results.json').write_text(json.dumps(evidence,indent=2)+'\n')
    raise SystemExit(result)
