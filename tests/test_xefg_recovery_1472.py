#!/usr/bin/env python3
"""Production XeFG recovery and initialized depth regression, CPU-only SDK/COM boundaries.

Regression mutations: retain the fatal latch after successful same-handle init;
clear it before initialization/GetSwapChainPtr completes; discard locally accepted
init flags when the optional query is unavailable; prefer requested over queried
flags; retain the old reversed flag after a forward-depth reinit.

CreateSwapchainContext, both complete CreateSwapchain entry bodies, Activate,
ResetPublishedState, PublishInitializedCapacity, OpenAdmissionSlot, Destroy and
Shutdown are extracted verbatim from production. The fatal dispatch state is a
fixture precondition; Windows COM/SDK calls and diagnostics are boundary doubles.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess
p=argparse.ArgumentParser()
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
p.add_argument('--out',type=Path,required=True)
p.add_argument('--source',type=Path,help='Optional production .cpp snapshot for baseline regression runs')
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
src=(a.source or a.repo/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
def extract(sig):
    start=src.index(sig);end=src.index('{',start)+1;depth=1
    while depth:
        depth+=(src[end]=='{')-(src[end]=='}');end+=1
    return src[start:end]
bodies='\n'.join(extract(s) for s in [
    'bool XeFG_Dx12::CanEnterSwapchainFactory(', 'bool XeFG_Dx12::PrepareSwapchainInitialization()', 'bool XeFG_Dx12::CreateSwapchainContext(', 'bool XeFG_Dx12::DestroySwapchainContext()',
    'bool XeFG_Dx12::Shutdown()', 'bool XeFG_Dx12::TryDeactivate()', 'bool XeFG_Dx12::CreateSwapchainInternal(',
    'bool XeFG_Dx12::CreateSwapchain1Internal(', 'void XeFG_Dx12::PublishTelemetryFailure(',
    'void XeFG_Dx12::ResetPresentState()', 'void XeFG_Dx12::ClearPublishedContext()', 'void XeFG_Dx12::ResetPublishedState()', 'void XeFG_Dx12::PublishInitializedCapacity(',
    'void XeFG_Dx12::Activate()', 'bool XeFG_Dx12::OpenAdmissionSlot('])
# Older snapshots had no forwarding guard. Keep baseline replays executable so
# the new cases fail on behavior, even though that revision lacks the API.
if 'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(' in src:
 bodies=extract('xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(')+'\n'+extract('bool XeFG_Dx12::PresentSafe(')+'\n'+bodies
else:
 bodies='bool XeFG_Dx12::PresentSafe(bool)const{return true;}\n'+bodies
stub='#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFGMemoryTelemetry.h').resolve())+'"\n'+'#include "'+str((a.repo/'tests/host_progress_boundary_stub.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/diagnostics/XeFgFallback116.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/telemetry/MfgTelemetry.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFG_DynamicSamples.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFGFrameAdmission.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFG_Capacity.h').resolve())+'"\n'+r'''
#include <atomic>
#include <climits>
#include <functional>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <string>
#include <thread>
#include <vector>
#define BUFFER_COUNT 4
using UINT64=std::uint64_t;
#define DONT_USE_XMX
#define LOG_ERROR(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
#define IID_PPV_ARGS(x) reinterpret_cast<void**>(x)
#define FAILED(x) ((x)<0)
using HWND=void*;using UINT=unsigned;using IUnknown=void;
constexpr int S_OK=0;
int factoryResult=0;
struct ID3D12Device{};struct IDXGIFactory2{};
struct IDXGIFactory{int QueryInterface(void** out){static IDXGIFactory2 f;*out=&f;return factoryResult;}};
struct IDXGISwapChain{};struct IDXGISwapChain1{};
struct Sample{unsigned Count=1,Quality=0;};struct Rational{unsigned Numerator=60,Denominator=1;};
struct BufferDesc{unsigned Width=1920,Height=1080;int Format=0,Scaling=0,ScanlineOrdering=0;Rational RefreshRate;};
struct DXGI_SWAP_CHAIN_DESC{struct BufferDesc BufferDesc;Sample SampleDesc;unsigned BufferCount=2,BufferUsage=0,Flags=0;int SwapEffect=0;HWND OutputWindow=nullptr;bool Windowed=true;};
struct DXGI_SWAP_CHAIN_DESC1{unsigned Width=1920,Height=1080,BufferCount=2,BufferUsage=0,Flags=0;int AlphaMode=0,Format=0,Scaling=0,SwapEffect=0;bool Stereo=false;Sample SampleDesc;};
struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC{Rational RefreshRate;int Scaling=0,ScanlineOrdering=0;bool Windowed=true;};
constexpr int DXGI_ALPHA_MODE_IGNORE=0,DXGI_MODE_SCALING_CENTERED=0,DXGI_MODE_SCALING_STRETCHED=1,DXGI_MODE_SCALING_UNSPECIFIED=2,DXGI_SCALING_ASPECT_RATIO_STRETCH=0,DXGI_SCALING_STRETCH=1,DXGI_SCALING_NONE=2;
struct ID3D12CommandQueue{int GetDevice(void**){return -1;}};
namespace Microsoft::WRL{template<class T>struct ComPtr{T* p=nullptr;ComPtr& operator=(T* v){p=v;return *this;}T* Get(){return p;}bool operator==(std::nullptr_t){return !p;}T** operator&(){return &p;}};}
bool CheckForRealObject(const char*,void*,void**){return false;}
using xefg_swapchain_handle_t=void*;using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0,XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG=0;
constexpr unsigned XEFG_SWAPCHAIN_INIT_FLAG_NONE=0,XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH=1,XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV=2,XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV=4,XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA=8;
namespace FG_Flags{constexpr unsigned InvertedDepth=1,JitteredMVs=2,DisplayResolutionMVs=4;}
struct xefg_swapchain_properties_t{unsigned maxSupportedInterpolations=5;};
struct xefg_swapchain_d3d12_init_params_t{unsigned maxInterpolatedFrames=0,initFlags=0;};
int createCalls=0,acquireCalls=0,attachCalls=0,destroyCalls=0,releaseCalls=0,objectsCalls=0,initCalls=0,published=0;
int attachResult=0,destroyResult=0,initResult=0,ptrResult=0;bool noXell=false,providerReady=true;
int createResult=0,queryResult=0,enableResult=0,enabledCalls=0;bool queryAvailable=true;
unsigned appliedFlags=0,appliedMax=5,submittedFlags=0;
std::function<void()> duringInit;
std::vector<std::string> events;
template<class T>struct Option{T current{};T value_or_default()const{return current;}void set_volatile_value(T v){current=v;}};
struct Config{Option<bool> DlssNrPresent,ForceXeLL,FGXeFGDepthInverted,FGXeFGJitteredMV,FGXeFGHighResMV,FGUIPremultipliedAlpha,FGXeFGIgnoreInitChecks;Option<int> FGXeFGInterpolationCount{3};int FGInterpolationCount(int n){return n;}static Config* Instance(){static Config c;return &c;}};
struct Feature{int RenderWidth(){return 1280;}int DisplayWidth(){return 1920;}};
namespace GameQuirk{constexpr unsigned ForceFGRenderSizeMVs=1;}
namespace LegacyLatency{bool timelineOwner=true;bool CheckTimelineOwner(){return timelineOwner;}}
// Formatting is diagnostic only; GCC on the CPU fixture has no Windows <format> implementation.
namespace std{template<class... A>string format(const char*,A&&...){return {};}}
namespace xefg_diag{std::string lastActivate;double lastActivateMs=0;unsigned activateLines=0;bool Due(std::string&,const std::string&,double&,unsigned&){return false;}}
enum class SwapchainInteropApi{None,Dx9wDx12};enum class FGInput{Upscaler,ForceXeLL};
struct State{
 // Metadata boundary spy; the S8 fixture separately asserts retirement ordering and exact generation.
 struct InputRetirement { unsigned calls=0;void* owner=nullptr;std::uint64_t generation=0;
  void modernRetireContext(void* value,std::uint64_t serial){++calls;owner=value;generation=serial;}
 } slFGInputs;
Feature* currentFeature=nullptr;unsigned gameQuirks=0;bool fgChanged=false,isShuttingDown=false;void* currentFGSwapchain=nullptr;ID3D12Device* currentD3D12Device=nullptr;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;FGInput activeFgInput=FGInput::Upscaler;static State& Instance(){static State s;return s;}};
namespace XeFGProxy{
void* Module(){return providerReady?reinterpret_cast<void*>(1):nullptr;}bool InitXeFG(){return providerReady;}
int Create(ID3D12Device*,void** out){++createCalls;events.push_back("create");*out=reinterpret_cast<void*>(10+createCalls);return createResult;}auto D3D12CreateContext(){return &Create;}
int Log(void*,int,void*,void*){return 0;}auto SetLoggingCallback(){return &Log;}
int Attach(void*,void*){++attachCalls;events.push_back("attach");return attachResult;}auto SetLatencyReduction(){return &Attach;}
int DestroyImpl(void*){++destroyCalls;events.push_back("destroy");return destroyResult;}auto Destroy(){return &DestroyImpl;}
int Props(void*,xefg_swapchain_properties_t* p){p->maxSupportedInterpolations=5;return 0;}auto GetProperties(){return &Props;}
int SetCount(void*,unsigned){return 0;}auto SetNumInterpolatedFrames(){return &SetCount;}
int Init(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,ID3D12CommandQueue*,IDXGIFactory2*,xefg_swapchain_d3d12_init_params_t* p){++initCalls;submittedFlags=p->initFlags;if(duringInit)duringInit();events.push_back("init");return initResult;}auto D3D12InitFromSwapChainDesc(){return &Init;}
int Ptr(void*,void** out){*out=reinterpret_cast<void*>(20);return ptrResult;}auto D3D12GetSwapChainPtr(){return &Ptr;}
int Enabled(void*,bool enabled){if(enabled)++enabledCalls;return enableResult;}auto SetEnabled(){return &Enabled;}
int Query(void*,xefg_swapchain_d3d12_init_params_t* p){p->maxInterpolatedFrames=appliedMax;p->initFlags=appliedFlags;return queryResult;}
auto D3D12GetInitializationParameters(){return queryAvailable?&Query:nullptr;}
}
namespace InputCommon{void* acquire_xefg_xell(ID3D12Device*){++acquireCalls;return noXell?nullptr:reinterpret_cast<void*>(3);}void release_xefg_xell(){++releaseCalls;events.push_back("release-xell");}}
namespace MenuOverlayDx{int CleanupRenderTarget(bool,void*){return S_OK;}}
class XeFG_Dx12{public:
 xefg::MemoryTelemetry _memoryTelemetry;
 bool _uiComposition=false;std::optional<bool> _haveHudless;
 void* _swapChainContext=nullptr;void* _fgContext=nullptr;std::atomic<bool> _destroyCallInProgress{false};bool _swapchainDestroyUncertain=false;bool _swapChainContextReady=false,_xefgXellAcquired=false,_interpolationFailed=false;int _framesToInterpolate=0,_maxInterpolationCount=1;unsigned _width=0,_height=0;struct{unsigned flags=0;} _constants;
 bool _capacityReady=false;std::atomic<int> _requestedInterpolations{0},_publishedCapacity{0},_acceptedInterpolations{0};std::atomic<unsigned> _lastPresentedFrames{0};ID3D12CommandQueue* _gameCommandQueue=nullptr;void* _swapChain=nullptr;HWND _hwnd=nullptr;
 // Actual initialization retains this queue alias; this recovery fixture records no GPU inputs.
 ID3D12CommandQueue* _applicationCommandQueue103=nullptr;
 xefg::DynamicSamples _dynamicSamples;
 std::atomic<uint64_t> _streamlineStatusGeneration{1};
 uint64_t _admissionEpoch=1,_suppressedThrough=0,_successfulPresents=0,_probeCompleteSerial=0,_sdkContextGeneration=0;uint32_t _sdkIdHighWatermark=0;
 xefg::SlotAdmission _admissionSlots[4]{};xefg::FrameKey _preparedFrame{};
 bool _presentPrepared=false,_admissionSuppressed=false,_admissionFailed=false,_admissionRejected=false,_initializedReversedDepth=false,_slInputFlagsKnown=false;
 uint32_t _slInputFlags=0;uintptr_t _presentOwnerIdentity=0;
 inline static void* xefgLogCallback=nullptr;
 bool CanEnterSwapchainFactory(bool) const;bool PrepareSwapchainInitialization();bool CreateSwapchainContext(ID3D12Device*);bool DestroySwapchainContext();bool Shutdown();
 std::atomic<bool> _shutdownInProgress{false};
 enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    bool PresentSafe(bool)const; xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess; xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    bool TryDeactivate();bool _waitingNewFrameData=false;bool SubmitUICommandList(UINT){return true;}
 void PublishTelemetryFailure(Lemmylevni::Telemetry::Issue);
 bool CreateSwapchainInternal(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**);
 bool CreateSwapchain1Internal(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**);
 bool _isActive=false,_generationOff=false,_infiniteDepth=false,_lowResMV=true;unsigned _lastDispatchedFrame=0;
 uint64_t _frameCount=1;XeFGCapacity _capacity;
 struct{void Restart(){}void Reset(){}void Resume(){}}_dynamicCount,_dynamicCap;
 static uintptr_t PresentOwnerIdentity(void* p){return reinterpret_cast<uintptr_t>(p);}
 int GetIndex(){return _frameCount%BUFFER_COUNT;}unsigned LatencyFrameId(uint64_t f){return f;}
 bool RearmAdmission(){return true;}bool IsLowResMV(){return _lowResMV;}
 void Activate();void Deactivate(){_isActive=false;}bool OpenAdmissionSlot(int);
 void ResetPresentState();void ClearPublishedContext();void ResetPublishedState();void PublishInitializedCapacity();void DestroyFGContext(){_fgContext=nullptr;}void ReleaseObjects(){++objectsCalls;}
};
'''

main=r'''
void require(bool value,const char* reason){if(!value){std::cerr<<"FAIL "<<reason<<'\n';std::exit(1);}}
void projection(XeFG_Dx12& fg,bool reversed){
 ++fg._frameCount;require(fg.OpenAdmissionSlot(fg.GetIndex()),"production source admission");
 auto& slot=fg._admissionSlots[fg.GetIndex()];
 xefg::Projection matrix{};
 require(xefg::BuildLhProjection({.1,1000,1,16.0/9,slot.reversed,false},matrix),"valid projection");
 auto z=[&](double d){return (d*matrix[10]+matrix[14])/d;};
 require(std::abs(z(.1)-(reversed?1:0))<1e-5,"near depth endpoint follows initialized flags");
 require(std::abs(z(1000)-(reversed?0:1))<1e-5,"far depth endpoint follows initialized flags");
}
int main(int argc,char**argv){
 require(argc==2,"case argument");std::string mode=argv[1];
 ID3D12Device device;State::Instance().currentD3D12Device=&device;
 XeFG_Dx12 fg;IDXGIFactory factory;ID3D12CommandQueue queue;
 const bool path1=mode.ends_with("1");
 unsigned requestedW=1920,requestedH=1080;
 auto start=[&]{if(path1){DXGI_SWAP_CHAIN_DESC1 d;d.Width=requestedW;d.Height=requestedH;IDXGISwapChain1* sc=nullptr;return fg.CreateSwapchain1Internal(&factory,&queue,nullptr,&d,nullptr,&sc);}DXGI_SWAP_CHAIN_DESC d;d.BufferDesc.Width=requestedW;d.BufferDesc.Height=requestedH;IDXGISwapChain* sc=nullptr;return fg.CreateSwapchainInternal(&factory,&queue,&d,&sc);};
 auto blocked=[&]{const auto calls=enabledCalls;fg.Activate();require(!fg._isActive&&enabledCalls==calls,"failed initialization cannot activate");};
 if(mode.starts_with("force-xell")){
  State::Instance().activeFgInput=FGInput::ForceXeLL;
  enableResult=mode.starts_with("force-xell-failed")?-1:0;
  require(start(),"otherwise complete ForceXeLL swapchain initialization");
  require(enabledCalls==1 && fg.PresentSafe(false)==(enableResult==0),"ForceXeLL direct On outcome");
  if(enableResult!=0){
   fg.ResetPresentState();require(!fg.PresentSafe(false),"publication reset must retain failed On");
   require(!fg.Shutdown() && !fg.PresentSafe(false),"failed Off during retirement retains ambiguity");
   enableResult=0;require(fg.Shutdown() && start(),"retire then allocate and initialize again");
   require(fg.PresentSafe(false) && createCalls==2,"fresh ForceXeLL context may present without guides");
  }
 }else if(mode.starts_with("activate-during-forward")){
  require(start(),"swapchain created");
  fg._fgContext=fg._swapChainContext;
  {
   xefg::GenerationAccess::Lease forwarding(&fg._generationAccess,xefg::GenerationAccess::Operation::Display);
   require(bool(forwarding),"first real display acquired");
   std::thread racing([&]{fg.Activate();}); racing.join();
   require(!fg._isActive && enabledCalls==0 && fg.PresentSafe(false),"unleased direct Activate cannot enter SDK during real-only forwarding");
  }
  fg.Activate();require(fg._isActive && enabledCalls==1 && fg.PresentSafe(true),"uncontended Activate resumes");
 }else if(mode.starts_with("color-reinit")){
  require(start(),"initial creation");
  fg._uiComposition=true;fg._haveHudless=true;
  requestedW=2560;requestedH=1440;
  require(start(),"retained context swapchain reinitialization");
  require(!fg._uiComposition,"composition cache follows new SDK disabled default");
  require(!fg._haveHudless.has_value(),"first frame in new context has no prior HUD-less guide");
  require(fg._width==2560 && fg._height==1440,"new swapchain dimensions used for color tagging");
 }else if(mode.starts_with("recover")){
  require(start(),"initial creation");fg._fgContext=fg._swapChainContext;auto retained=fg._swapChainContext;
  const auto generation=fg._sdkContextGeneration;fg._sdkIdHighWatermark=72;
  fg._interpolationFailed=true;blocked();
  require(start(),"same-handle reinitialization succeeds");
  require(fg._swapChainContext==retained&&createCalls==1,"same SDK handle reused");
  require(fg._sdkContextGeneration==generation&&fg._sdkIdHighWatermark==72,"SDK ID history preserved");
  require(!fg._isActive&&enabledCalls==0,"successful reinit does not blindly activate");
  fg.Activate();require(fg._isActive&&enabledCalls==1,"successful reinit permits normal activation");
 }else if(mode.starts_with("failed-init")||mode.starts_with("failed-pointer")||mode.starts_with("failed-factory")){
  require(start(),"initial creation");fg._fgContext=fg._swapChainContext;fg._interpolationFailed=true;
  if(mode.starts_with("failed-init"))initResult=1;
  if(mode.starts_with("failed-pointer"))ptrResult=1;
  if(mode.starts_with("failed-factory"))factoryResult=-1;
  require(!start(),"injected reinit failure");blocked();
  require(!fg._capacityReady&&!fg._slInputFlagsKnown&&!fg._initializedReversedDepth,"failed init clears publication");
  initResult=ptrResult=factoryResult=0;require(start(),"later retry succeeds");
  fg.Activate();require(fg._isActive,"retry after failed reinit can activate");
 }else if(mode.starts_with("healthy-init-failed")||mode.starts_with("healthy-pointer-failed")||mode.starts_with("healthy-factory-failed")){
  require(start(),"initial healthy creation");fg._fgContext=fg._swapChainContext;
  if(mode.starts_with("healthy-init"))initResult=1;
  if(mode.starts_with("healthy-pointer"))ptrResult=1;
  if(mode.starts_with("healthy-factory"))factoryResult=-1;
  require(!start(),"healthy context reinit fails");blocked();
 }else if(mode.starts_with("new-handle-failed")||mode.starts_with("during-init")){
  fg._interpolationFailed=mode.starts_with("new-handle-failed");fg._fgContext=reinterpret_cast<void*>(10);
  if(mode.starts_with("new-handle-failed"))initResult=1;
  bool called=false;
  duringInit=[&]{called=true;blocked();};
  const bool ok=start();require(called,"SDK initialization boundary reached");
  if(mode.starts_with("new-handle-failed")){require(!ok,"new handle failed init");blocked();}
  else{require(ok,"new handle successful init");fg.Activate();require(fg._isActive,"safe completion permits activate");}
 }else if(mode.starts_with("activation-gates")){
  require(start(),"initial creation");fg._interpolationFailed=true;require(start(),"successful reinit");
  blocked(); // No FG context exists yet.
  fg._fgContext=fg._swapChainContext;fg._lowResMV=false;blocked();
  fg._lowResMV=true;LegacyLatency::timelineOwner=false;blocked();LegacyLatency::timelineOwner=true;
  enableResult=1;fg.Activate();require(!fg._isActive,"SDK enable failure keeps FG inactive");
  require(!fg.PresentSafe(true),"failed On invalidates even a previously prepared frame");
  enableResult=0;blocked();
  require(fg.TryDeactivate() && fg.PresentSafe(false),"explicit successful Off recovers");
  fg.Activate();require(fg._isActive,"all normal activation gates remain required");
 }else if(mode.starts_with("depth-")){
  const bool reversed=mode.find("reversed")!=std::string::npos;
  Config::Instance()->FGXeFGDepthInverted.current=reversed;
  Config::Instance()->FGXeFGJitteredMV.current=true;Config::Instance()->FGXeFGHighResMV.current=true;
  Config::Instance()->FGUIPremultipliedAlpha.current=true;
  queryAvailable=mode.find("missing")==std::string::npos;
  queryResult=mode.find("failed")!=std::string::npos?1:0;
  const bool overridden=mode.find("override")!=std::string::npos;
  appliedFlags=overridden?(reversed?0:1):(reversed?7:6);
  if(mode.find("bad-capacity")!=std::string::npos)appliedMax=0;
  require(start(),"depth initialization");
  require(submittedFlags==(reversed?7u:6u),"requested SDK conventions");
  const bool effective=overridden?!reversed:reversed;
  projection(fg,effective);
  require(fg._slInputFlagsKnown,"successful local initialization retains known conventions");
  require(fg._slInputFlags==(queryAvailable&&queryResult==0?appliedFlags:submittedFlags),"successful query wins; otherwise local request retained");
  if(!queryAvailable||queryResult!=0||appliedMax==0)
   require(fg._publishedCapacity==0&&fg._acceptedInterpolations==0&&fg._maxInterpolationCount==1,"unconfirmed capacity stays conservative");
  // A failed reinit must not leak submitted flags, even though this handle was initialized before.
  Config::Instance()->FGXeFGDepthInverted.current=!reversed;initResult=1;
  require(!start(),"failed depth reinit");require(!fg._slInputFlagsKnown&&!fg._initializedReversedDepth,"failed attempt exposes no stale conventions");
  initResult=0;queryAvailable=false;require(start(),"changed depth reinit");projection(fg,!reversed);
 }else if(mode.starts_with("external-")){
  fg._swapChainContext=reinterpret_cast<void*>(10);fg._swapChain=reinterpret_cast<void*>(20);
  queryAvailable=mode.find("missing")==std::string::npos;queryResult=mode.find("failed")!=std::string::npos?1:0;
  appliedFlags=1;fg.PublishInitializedCapacity();
  if(queryAvailable&&queryResult==0){require(fg._slInputFlagsKnown,"external successful query supplies conventions");projection(fg,true);}
  else require(!fg._slInputFlagsKnown&&!fg._initializedReversedDepth&&fg._slInputFlags==0,"external unqueried context must not invent flags");
 }else return 2;
 std::cout<<"PASS production XeFG recovery "<<mode<<'\n';
}
'''
unit=a.out/'recovery.cpp';binary=a.out/'recovery';unit.write_text(stub+bodies+main)
cases=[name+str(path) for name in ['force-xell','force-xell-failed','activate-during-forward','color-reinit','recover','failed-init','failed-pointer','failed-factory','new-handle-failed','during-init','activation-gates','healthy-init-failed','healthy-pointer-failed','healthy-factory-failed'] for path in (0,1)]
cases += ['depth-'+query+'-'+direction+str(path) for query in ['missing','failed','queried','override','bad-capacity-override'] for direction in ['forward','reversed'] for path in (0,1)]
cases += ['external-missing','external-failed','external-queried']
commands=[('compile',['c++','-include',str(a.repo/'OptiScaler/framegen/xefg/XeFGPresentObservation.h'), '-include', str(a.repo/'OptiScaler/framegen/xefg/XeFGCutContinuity.h'), '-include', str(a.repo/'OptiScaler/misc/StageTiming103.h'),'-std=c++20','-O0','-g','-fsanitize=undefined',str(unit),'-o',str(binary)])]+[(name,[str(binary),name]) for name in cases]
records=[]
for name,cmd in commands:
 r=subprocess.run(cmd,capture_output=True,text=True);(a.out/(name+'.log')).write_text(r.stdout+r.stderr)
 records.append({'name':name,'exit_code':r.returncode});print(name,r.returncode,flush=True)
 if name=='compile' and r.returncode:break
(a.out/'results.json').write_text(json.dumps({'commands':records,'production_bodies_sha256':hashlib.sha256(bodies.encode()).hexdigest(),'gpu_tested':False},indent=2))
raise SystemExit(int(any(r['exit_code'] for r in records)))
