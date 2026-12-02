#!/usr/bin/env python3
"""Execute complete production XeFG startup/teardown against failing SDK boundaries.

Catches ignored XeLL setup failures, reuse of a partial context after failed
cleanup, fabricated Shutdown success, and regressions to normal/idempotent setup.
Only Windows COM and SDK operations are CPU boundary doubles; both complete
CreateSwapchain entry bodies and Create/Destroy/Shutdown are unmodified source.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);p.add_argument('--source',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
src=(a.source or a.repo/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
def extract(sig,source=src):
 s=source.index(sig);l=source.index('{',s);e=l+1;d=1
 while d:d+=(source[e]=='{')-(source[e]=='}');e+=1
 return source[s:e]
bodies='\n'.join(extract(s) for s in [
    'bool XeFG_Dx12::CanEnterSwapchainFactory(', 'bool XeFG_Dx12::PrepareSwapchainInitialization()', 'bool XeFG_Dx12::CreateSwapchainContext(', 'bool XeFG_Dx12::DestroySwapchainContext()',
    'bool XeFG_Dx12::Shutdown()', 'bool XeFG_Dx12::TryDeactivate()',
    'bool XeFG_Dx12::CreateSwapchainInternal(', 'bool XeFG_Dx12::CreateSwapchain1Internal(',
    'void XeFG_Dx12::PublishTelemetryFailure(', 'void XeFG_Dx12::ResetPresentState()',
    'void XeFG_Dx12::ClearPublishedContext()', 'void XeFG_Dx12::ResetPublishedState()',
    'std::uintptr_t XeFG_Dx12::PresentOwnerIdentity(', 'XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource(',
    'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource&', 'bool XeFG_Dx12::QualifyPresentReceipt(',
    'bool XeFG_Dx12::CanRestoreRetainedSwapchain()', 'bool XeFG_Dx12::RebindRetainedSwapchain(', 'bool XeFG_Dx12::OpenAdmissionSlot(',
    'std::optional<xefg::FrameKey> XeFG_Dx12::BindSourceFrame(', 'xefg::ColorRect XeFG_Dx12::DisplayRegion('])
if 'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(' in src:
 bodies=extract('xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(')+'\n'+bodies
base=(a.repo/'OptiScaler/framegen/IFGFeature_Dx12.cpp').read_text()
hooks=(a.repo/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
bodies+='\n'+'\n'.join(extract('bool IFGFeature_Dx12::'+entry+'(',base).replace('IFGFeature_Dx12::','XeFG_Dx12::',1)
                         for entry in ('CreateSwapchain','CreateSwapchain1'))
bodies+='\n'+'\n'.join(extract('HRESULT FGHooks::'+entry+'(',hooks) for entry in ('CreateSwapChain','CreateSwapChainForHwnd'))
bodies+='\n'+extract('bool FGHooks::IsSecondWindow(',hooks)
stub='#include "'+str((a.repo/'tests/host_progress_boundary_stub.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/diagnostics/XeFgFallback116.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/StreamlineInputGeneration.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/telemetry/MfgTelemetry.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFG_DynamicSamples.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFGMemoryTelemetry.h').resolve())+'"\n'+\
 '#include "'+str((a.repo/'OptiScaler/framegen/xefg/XeFGFrameAdmission.h').resolve())+'"\n'+r'''
#include <atomic>
#include <cassert>
#include <cstddef>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <vector>
#define DONT_USE_XMX
#define LOG_ERROR(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
#define IID_PPV_ARGS(x) reinterpret_cast<void**>(x)
#define FAILED(x) ((x)<0)
using HWND=void*;using UINT=unsigned;using UINT64=std::uint64_t;using HRESULT=int;
constexpr int BUFFER_COUNT=4;
constexpr int S_OK=0,E_FAIL=-1,E_NOINTERFACE=-2,E_INVALIDARG=-3,DXGI_ERROR_WAS_STILL_DRAWING=-4;
struct ID3D12Device{};struct IDXGIFactory2{};
struct IDXGIFactory{int QueryInterface(void** out){static IDXGIFactory2 f;*out=&f;return 0;}};
struct IUnknown{IUnknown* controller=this;unsigned refs=1;HRESULT QueryInterface(void** out){*out=controller;++controller->refs;return S_OK;}void AddRef(){++refs;}unsigned Release(){return --refs;}};
struct IDXGISwapChain:IUnknown{int resizes=0;HRESULT ResizeBuffers(UINT,UINT,UINT,int,UINT){++resizes;return S_OK;}};struct IDXGISwapChain1:IDXGISwapChain{};
struct IDXGIOutput{};
struct Sample{unsigned Count=1,Quality=0;};struct Rational{unsigned Numerator=60,Denominator=1;};
struct BufferDesc{unsigned Width=1920,Height=1080;int Format=0,Scaling=0,ScanlineOrdering=0;Rational RefreshRate;};
struct DXGI_SWAP_CHAIN_DESC{struct BufferDesc BufferDesc;Sample SampleDesc;unsigned BufferCount=2,BufferUsage=0,Flags=0;int SwapEffect=0;HWND OutputWindow=nullptr;bool Windowed=true;};
struct DXGI_SWAP_CHAIN_DESC1{unsigned Width=1920,Height=1080,BufferCount=2,BufferUsage=0,Flags=0;int AlphaMode=0,Format=0,Scaling=0,SwapEffect=0;bool Stereo=false;Sample SampleDesc;};
struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC{Rational RefreshRate;int Scaling=0,ScanlineOrdering=0;bool Windowed=true;};
constexpr int DXGI_ALPHA_MODE_IGNORE=0,DXGI_MODE_SCALING_CENTERED=0,DXGI_MODE_SCALING_STRETCHED=1,DXGI_MODE_SCALING_UNSPECIFIED=2,DXGI_SCALING_ASPECT_RATIO_STRETCH=0,DXGI_SCALING_STRETCH=1,DXGI_SCALING_NONE=2;
constexpr int DXGI_SWAP_EFFECT_SEQUENTIAL=1,DXGI_SWAP_EFFECT_DISCARD=2,DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL=3,DXGI_SWAP_EFFECT_FLIP_DISCARD=4;
struct ID3D12CommandQueue:IUnknown{int GetDevice(void**){return -1;}};
namespace Microsoft::WRL{template<class T>struct ComPtr{T* p=nullptr;ComPtr& operator=(T* v){p=v;return *this;}T* Get(){return p;}bool operator==(std::nullptr_t){return !p;}T** operator&(){return &p;}};}
bool CheckForRealObject(const char*,void*,IUnknown**){return false;}
using xefg_swapchain_handle_t=void*;using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0,XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG=0;
constexpr unsigned XEFG_SWAPCHAIN_INIT_FLAG_NONE=0,XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH=1,XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV=2,XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV=4,XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA=8;
namespace FG_Flags{constexpr unsigned InvertedDepth=1,JitteredMVs=2,DisplayResolutionMVs=4;}
struct xefg_swapchain_properties_t{unsigned maxSupportedInterpolations=5;};
struct xefg_swapchain_d3d12_init_params_t{unsigned maxInterpolatedFrames=0,initFlags=0;};
int createCalls=0,acquireCalls=0,attachCalls=0,destroyCalls=0,releaseCalls=0,objectsCalls=0,initCalls=0,published=0,enableCalls=0;
int createResult=0,attachResult=0,destroyResult=0,initResult=0,ptrResult=0,menuCleanupResult=0,menuCleanupCalls=0;bool nullCreate=false,noXell=false,providerReady=true,destroyAvailable=true;
std::vector<std::string> events;
std::function<void()> insideDestroy;
template<class T>struct Option{T current{};T value_or_default()const{return current;}void set_volatile_value(T v){current=v;}};
struct Config{Option<bool> DlssNrPresent,ForceXeLL,FGXeFGDepthInverted,FGXeFGJitteredMV,FGXeFGHighResMV,FGUIPremultipliedAlpha,FGPreserveSwapChain,FGDontUseSwapchainBuffers;Option<int> FGXeFGInterpolationCount{3};int FGInterpolationCount(int n){return n;}static Config* Instance(){static Config c;return &c;}};
enum class SwapchainInteropApi{None,Dx9wDx12};enum class FGInput{Upscaler,ForceXeLL};
enum class FGOutput{FSRFG,XeFG,DLSSG,Reprojection};
struct XeFG_Dx12;
struct State{
 // Metadata boundary spy; the S8 fixture separately asserts retirement ordering and exact generation.
 struct InputRetirement { unsigned calls=0;void* owner=nullptr;std::uint64_t generation=0;
  void modernRetireContext(void* value,std::uint64_t serial){++calls;owner=value;generation=serial;}
 } slFGInputs;
IDXGISwapChain* currentWrappedSwapchain=nullptr;IDXGISwapChain* currentRealSwapchain=nullptr;bool fgChanged=false,isShuttingDown=false,skipHeapCapture=false;IDXGISwapChain* currentFGSwapchain=nullptr;IDXGISwapChain* currentSwapchain=nullptr;XeFG_Dx12* currentFG=nullptr;ID3D12Device* currentD3D12Device=nullptr;DXGI_SWAP_CHAIN_DESC currentSwapchainDesc;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;FGInput activeFgInput=FGInput::Upscaler;FGOutput activeFgOutput=FGOutput::XeFG;static State& Instance(){static State s;return s;}};
namespace XeFGProxy{
void* Module(){return providerReady?reinterpret_cast<void*>(1):nullptr;}bool InitXeFG(){return providerReady;}
int Create(ID3D12Device*,void** out){++createCalls;events.push_back("create");*out=nullCreate?nullptr:reinterpret_cast<void*>(10+createCalls);return createResult;}auto D3D12CreateContext(){return &Create;}
int Log(void*,int,void*,void*){return 0;}auto SetLoggingCallback(){return &Log;}
int Attach(void*,void*){++attachCalls;events.push_back("attach");return attachResult;}auto SetLatencyReduction(){return &Attach;}
int DestroyImpl(void*){++destroyCalls;events.push_back("destroy");if(insideDestroy)insideDestroy();return destroyResult;}auto Destroy(){return destroyAvailable?&DestroyImpl:nullptr;}
int Props(void*,xefg_swapchain_properties_t* p){p->maxSupportedInterpolations=5;return 0;}auto GetProperties(){return &Props;}
int SetCount(void*,unsigned){return 0;}auto SetNumInterpolatedFrames(){return &SetCount;}
int Init(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,ID3D12CommandQueue*,IDXGIFactory2*,xefg_swapchain_d3d12_init_params_t*){++initCalls;events.push_back("init");return initResult;}auto D3D12InitFromSwapChainDesc(){return &Init;}
int Ptr(void*,void** out){static IDXGISwapChain1 proxy;*out=&proxy;return ptrResult;}auto D3D12GetSwapChainPtr(){return &Ptr;}
int Enabled(void*,bool enabled){if(enabled)++enableCalls;return 0;}auto SetEnabled(){return &Enabled;}
}
namespace InputCommon{void* acquire_xefg_xell(ID3D12Device*){++acquireCalls;return noXell?nullptr:reinterpret_cast<void*>(3);}void release_xefg_xell(){++releaseCalls;events.push_back("release-xell");}}
namespace MenuOverlayDx{int CleanupRenderTarget(bool,void*){++menuCleanupCalls;return menuCleanupResult;}}
class XeFG_Dx12{public:
 xefg::MemoryTelemetry _memoryTelemetry;
 StreamlineInputGeneration streamlineInputGeneration;
 void* _swapChainContext=nullptr;void* _fgContext=nullptr;std::atomic<bool> _destroyCallInProgress{false};bool _swapchainDestroyUncertain=false;bool _swapChainContextReady=false,_xefgXellAcquired=false,_interpolationFailed=false;int _framesToInterpolate=0,_maxInterpolationCount=1;unsigned _width=0,_height=0;struct{unsigned flags=0;} _constants;
 bool _capacityReady=false;std::atomic<int> _requestedInterpolations{0},_publishedCapacity{0},_acceptedInterpolations{0};std::atomic<unsigned> _lastPresentedFrames{0};ID3D12CommandQueue* _gameCommandQueue=nullptr;void* _swapChain=nullptr;HWND _hwnd=nullptr;
 // Actual initialization retains this queue alias; this lifecycle fixture records no GPU inputs.
 ID3D12CommandQueue* _applicationCommandQueue103=nullptr;
 xefg::DynamicSamples _dynamicSamples;
 std::atomic<uint64_t> _streamlineStatusGeneration{1};
 uint64_t _admissionEpoch=1,_suppressedThrough=0,_successfulPresents=0,_probeCompleteSerial=0,_sdkContextGeneration=0;uint32_t _sdkIdHighWatermark=0;
 xefg::SlotAdmission _admissionSlots[4]{};xefg::FrameKey _preparedFrame{};
 bool _presentPrepared=false,_admissionSuppressed=false,_admissionFailed=false,_admissionRejected=false,_initializedReversedDepth=false,_slInputFlagsKnown=false;
 uint32_t _slInputFlags=0;uintptr_t _presentOwnerIdentity=0;
 struct PresentSource{uintptr_t owner=0;uint64_t epoch=0;bool foreign=false;explicit operator bool()const{return owner&&epoch;}};
 struct PresentTicket{xefg::PresentTicket sample;xefg::FrameKey frame;uintptr_t sourceOwner;bool prepared;};
 static uintptr_t PresentOwnerIdentity(IUnknown*);
 PresentSource QualifyPresentSource(IDXGISwapChain*) const;
 PresentTicket CapturePresentTicket(const PresentSource&);
 bool QualifyPresentReceipt(const PresentTicket&,HRESULT) const;
 bool CanRestoreRetainedSwapchain() const;
 bool CanEnterSwapchainFactory(bool) const;
 bool RebindRetainedSwapchain(IDXGISwapChain*,void*,std::uint64_t,std::uintptr_t);
 xefg::ColorRect DisplayRegion() const;
 bool OpenAdmissionSlot(int index);
 std::optional<xefg::FrameKey> BindSourceFrame(std::uint64_t,std::uint32_t);
 int AcceptedInterpolationCount()const{return _acceptedInterpolations.load();}
 bool IsActive()const{return _isActive;}bool IsPaused()const{return false;}
 inline static void* xefgLogCallback=nullptr;
 bool PrepareSwapchainInitialization();bool CreateSwapchainContext(ID3D12Device*);bool DestroySwapchainContext();bool Shutdown();
 std::atomic<bool> _shutdownInProgress{false};
 UINT64 _frameCount=1;
 int GetIndex(){return 0;}unsigned LatencyFrameId(UINT64 serial){return unsigned(serial);}bool RearmAdmission(){return true;}
 bool _infiniteDepth=false,_isActive=false,_generationOff=false;
 enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess; xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    bool TryDeactivate();bool _waitingNewFrameData=false;bool SubmitUICommandList(UINT){return true;}
 void PublishTelemetryFailure(Lemmylevni::Telemetry::Issue);
 bool CreateSwapchainInternal(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**);
 bool CreateSwapchain1Internal(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**);
 bool CreateSwapchain(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**,bool);
 bool CreateSwapchain1(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**,bool);
 HWND Hwnd() const{return _hwnd;}
 bool ReleaseSwapchain(HWND hwnd){return hwnd==_hwnd&&Shutdown();}
 void ResetPresentState();void ClearPublishedContext();void ResetPublishedState();void PublishInitializedCapacity(){++published;}void DestroyFGContext(){_fgContext=nullptr;}void ReleaseObjects(){++objectsCalls;}
};
using FSRFG_Dx12=XeFG_Dx12;using DLSSG_Dx12=XeFG_Dx12;using Reprojection_Dx12=XeFG_Dx12;
struct BridgeFGCreationScope{bool acquired=true;};struct ScopedSkipDxgiLoadChecks{};
int factoryWork=0,nativeWaits=0;
bool CheckForFGStatus(){++factoryWork;return true;}
HWND gameWindow=nullptr;
bool gameWindowExists=true,gameWindowVisible=true;
bool IsWindow(HWND hwnd){return hwnd==gameWindow&&gameWindowExists;}
bool IsWindowVisible(HWND hwnd){return hwnd==gameWindow&&gameWindowVisible;}
HRESULT WaitForFGOwner(IUnknown*){++nativeWaits;return S_OK;}
struct QueueIdleSet{void Add(ID3D12CommandQueue*){}};
std::shared_ptr<QueueIdleSet> fgIdleQueues;
IUnknown* fgQueueOwner=nullptr;
std::uintptr_t fgQueueOwnerIdentity=0;
std::uintptr_t FGSwapchainIdentity(IUnknown* owner){return reinterpret_cast<std::uintptr_t>(owner->controller);}
struct FGHooks{
 static inline HWND _hwnd=nullptr;
 static bool IsSecondWindow(HWND);
 static HRESULT CreateSwapChain(IDXGIFactory*,IUnknown*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**);
 static HRESULT CreateSwapChainForHwnd(IDXGIFactory*,IUnknown*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGIOutput*,IDXGISwapChain1**);
 static void SetFGSwapchain(IDXGISwapChain*,HWND){}
};
'''
main=r'''
int main(int argc,char**argv){
 assert(argc==2);std::string mode=argv[1];ID3D12Device device;State::Instance().currentD3D12Device=&device;
 Lemmylevni::Telemetry::SetEnabled(true);
 XeFG_Dx12 fg;IDXGIFactory factory;ID3D12CommandQueue queue;
 const bool path1=mode.ends_with("1");auto start=[&]{if(path1){DXGI_SWAP_CHAIN_DESC1 d;IDXGISwapChain1* sc=nullptr;return fg.CreateSwapchain1Internal(&factory,&queue,nullptr,&d,nullptr,&sc);}DXGI_SWAP_CHAIN_DESC d;IDXGISwapChain* sc=nullptr;return fg.CreateSwapchainInternal(&factory,&queue,&d,&sc);};
 if(mode.starts_with("public-")){
  assert(start());
  IDXGISwapChain1 liveProxy;const HWND hwnd=&queue;
  fg._hwnd=hwnd;fg._swapChain=&liveProxy;
  FGHooks::_hwnd=gameWindow=hwnd;
  auto& state=State::Instance();state.currentFG=&fg;state.currentFGSwapchain=state.currentSwapchain=&liveProxy;
  DXGI_SWAP_CHAIN_DESC desc;desc.OutputWindow=hwnd;DXGI_SWAP_CHAIN_DESC1 desc1;
  IDXGISwapChain* out=nullptr;IDXGISwapChain1* out1=nullptr;
  unsigned admissions=0;
  const auto preserved=[&]{
   admissions+=fg.CreateSwapchain(&factory,&queue,&desc,&out,true);
   admissions+=fg.CreateSwapchain1(&factory,&queue,hwnd,&desc1,nullptr,&out1,true);
  };
  const auto native=[&]{
   if(path1)admissions+=FGHooks::CreateSwapChainForHwnd(&factory,&queue,hwnd,&desc1,nullptr,nullptr,&out1)==S_OK;
   else admissions+=FGHooks::CreateSwapChain(&factory,&queue,&desc,&out)==S_OK;
  };
  const bool windowRouting=mode.starts_with("public-window-");
  const bool inFlight=mode=="public-inflight"||mode=="public-window-inflight";
  const bool nativeMode=mode.starts_with("public-native");
  bool routesMatch=true;
  const auto verifyWindowRoutes=[&]{
   const HWND other=&desc1;
   struct Route {const char* label;HWND target;bool gameExists,gameVisible;HRESULT expected;};
   const Route routes[]={
    {"visible-secondary",other,true,true,E_NOINTERFACE},
    {"active-window",hwnd,true,true,DXGI_ERROR_WAS_STILL_DRAWING},
    {"hidden-window-replacement",other,true,false,DXGI_ERROR_WAS_STILL_DRAWING},
    {"destroyed-window-replacement",other,false,false,DXGI_ERROR_WAS_STILL_DRAWING},
   };
   for(const auto& route:routes){
    gameWindowExists=route.gameExists;gameWindowVisible=route.gameVisible;
    desc.OutputWindow=route.target;
    const auto legacy=FGHooks::CreateSwapChain(&factory,&queue,&desc,&out);
    const auto hwndResult=FGHooks::CreateSwapChainForHwnd(&factory,&queue,route.target,&desc1,nullptr,nullptr,&out1);
    if(legacy!=route.expected||hwndResult!=route.expected){
     std::cerr<<route.label<<" expected="<<route.expected<<" legacy="<<legacy<<" hwnd="<<hwndResult<<'\n';
     routesMatch=false;
    }
   }
  };
  Config::Instance()->FGPreserveSwapChain.current=!nativeMode;
  destroyResult=-1;
  if(inFlight)insideDestroy=[&]{if(windowRouting)verifyWindowRoutes();else{preserved();native();}};
  assert(!fg.Shutdown());
  if(!inFlight){
   if(windowRouting)verifyWindowRoutes();
   else if(nativeMode){destroyResult=0;native();} // An implicit retry would succeed.
   else preserved();
  }
  if(admissions||out||out1||liveProxy.resizes||liveProxy.refs!=1||destroyCalls!=1||initCalls!=1||factoryWork||nativeWaits){
   std::cerr<<"public admission="<<admissions<<" resize="<<liveProxy.resizes<<" proxyRefs="<<liveProxy.refs
            <<" destroy="<<destroyCalls<<" init="<<initCalls<<" factoryWork="<<factoryWork<<" wait="<<nativeWaits<<'\n';
   return 1;
  }
  assert(state.currentFGSwapchain==&liveProxy&&state.currentFG==&fg&&createCalls==1&&enableCalls==0);
  if(!routesMatch)return 1;
 }else if(mode=="restore-alias"){
  assert(start());
  IUnknown canonical;IDXGISwapChain oldProxy,recoveredProxy,foreignProxy;
  oldProxy.controller=recoveredProxy.controller=&canonical;
  const auto identity=reinterpret_cast<std::uintptr_t>(&canonical);
  const auto context=fg._swapChainContext;const auto sdkGeneration=fg._sdkContextGeneration;
  fg._swapChain=&oldProxy;fg._presentOwnerIdentity=identity;fg._sdkIdHighWatermark=44;
  fg._publishedCapacity=5;fg._acceptedInterpolations=3;fg._requestedInterpolations=4;fg._capacityReady=true;
  const auto previous=fg.QualifyPresentSource(&oldProxy);
  const auto before=fg.BindSourceFrame(fg._frameCount,44);assert(before);
  fg._preparedFrame=*before;fg._presentPrepared=true;
  const auto oldTicket=fg.CapturePresentTicket(previous);assert(fg.QualifyPresentReceipt(oldTicket,S_OK));
  menuCleanupResult=-1;assert(!fg.Shutdown()&&destroyCalls==0);
  const auto resumedEpoch=fg._admissionEpoch;assert(resumedEpoch!=previous.epoch);
  assert(!fg.RebindRetainedSwapchain(&foreignProxy,context,sdkGeneration,identity));
  assert(!fg.RebindRetainedSwapchain(&recoveredProxy,context,sdkGeneration,identity+1));
  assert(!fg.RebindRetainedSwapchain(&recoveredProxy,&canonical,sdkGeneration,identity));
  assert(!fg.RebindRetainedSwapchain(&recoveredProxy,context,sdkGeneration+1,identity));
  assert(fg._swapChain==&oldProxy);
  assert(fg.RebindRetainedSwapchain(&recoveredProxy,context,sdkGeneration,identity));
  assert(fg._sdkIdHighWatermark==44&&fg._sdkContextGeneration==sdkGeneration);
  assert(fg._publishedCapacity==5&&fg._acceptedInterpolations==3&&fg._requestedInterpolations==4&&fg._capacityReady);
  auto& state=State::Instance();state.currentFGSwapchain=&recoveredProxy;
  state.currentSwapchainDesc.BufferDesc.Width=2222;state.currentSwapchainDesc.BufferDesc.Height=1111;
  const auto region=fg.DisplayRegion();assert(region.width==2222&&region.height==1111);
  const auto current=fg.QualifyPresentSource(&recoveredProxy);
  ++fg._frameCount;const auto after=fg.BindSourceFrame(fg._frameCount,45);
  assert(current.owner==identity&&current.epoch==resumedEpoch&&after&&after->epoch==resumedEpoch&&canonical.refs==1);
  fg._preparedFrame=*after;fg._presentPrepared=true;
  assert(fg.QualifyPresentReceipt(fg.CapturePresentTicket(current),S_OK)&&!fg.QualifyPresentReceipt(oldTicket,S_OK));
 }else if(mode=="destroy-during-startup"){
  attachResult=1;destroyResult=-1;bool reentered=false,reused=false;
  insideDestroy=[&]{if(!reentered){reentered=true;reused=fg.CreateSwapchainContext(&device);}};
  assert(!start());
  if(!reentered||reused||destroyCalls!=1){std::cerr<<"in-flight startup Destroy was called "<<destroyCalls<<" times\n";return 1;}
 }else if(mode.starts_with("uncertain-")){
  assert(start());
  const auto original=fg._swapChainContext;
  fg._publishedCapacity=5;
  destroyResult=-1;assert(!fg.Shutdown()&&fg._swapChainContext==original);
  const auto retainedEpoch=fg._admissionEpoch;
  Config::Instance()->ForceXeLL.current=true;
  auto& state=State::Instance();state.activeFgInput=FGInput::ForceXeLL;
  const bool reused=mode=="uncertain-direct"?fg.CreateSwapchainContext(&device):
      mode=="uncertain-binding"?bool(fg.BindSourceFrame(fg._frameCount,19)):start();
  if(reused||initCalls!=1||enableCalls!=0){
   std::cerr<<"uncertain handle reused="<<reused<<" initCalls="<<initCalls<<" enableCalls="<<enableCalls<<'\n';return 1;
  }
  assert(createCalls==1&&destroyCalls==1&&fg._admissionEpoch==retainedEpoch&&fg._publishedCapacity==5);
  assert(fg._swapChainContext==original);
  destroyResult=0;assert(fg.Shutdown()&&!fg._swapChainContext);
  assert(start()&&fg._swapChainContext!=original&&createCalls==2&&destroyCalls==2&&initCalls==2&&enableCalls==1);
 }else if(mode=="pre-destroy-rejected"||mode=="pre-destroy-skipped"||mode=="pre-destroy-menu"||mode=="destroy-warning"||mode=="destroy-error-sticky"){
  assert(start());IDXGISwapChain chain;
  fg._swapChain=&chain;fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(static_cast<IUnknown*>(&chain));
  fg._publishedCapacity=5;fg._acceptedInterpolations=3;fg._requestedInterpolations=4;fg._capacityReady=true;
  fg._initializedReversedDepth=true;fg._slInputFlagsKnown=true;fg._slInputFlags=XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH;
  fg._preparedFrame={fg._admissionEpoch,15,3,27};fg._presentPrepared=true;
  const auto oldSource=fg.QualifyPresentSource(&chain);const auto oldTicket=fg.CapturePresentTicket(oldSource);
  const auto oldKey=reinterpret_cast<uintptr_t>(fg._swapChainContext);
  auto& telemetry=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native);
  telemetry.SetContext(oldKey);telemetry.SetCounts(oldKey,5,4,6);
  assert(fg.QualifyPresentReceipt(oldTicket,S_OK));
  if(mode=="destroy-warning"){
   destroyResult=2; // XEFG_SWAPCHAIN_RESULT_WARNING_OLD_DRIVER
   if(!fg.Shutdown()){std::cerr<<"positive SDK Destroy warning must allow acknowledged teardown\n";return 1;}
   assert(!fg._swapChainContext&&destroyCalls==1&&releaseCalls==1&&objectsCalls==1);
   assert(!fg.QualifyPresentSource(&chain)&&!telemetry.Read(1).capacity);
  }else if(mode=="destroy-error-sticky"){
   destroyResult=-1;
   assert(!fg.Shutdown()&&destroyCalls==1&&fg._swapChainContext&&releaseCalls==0&&objectsCalls==0);
   assert(!fg.CanRestoreRetainedSwapchain()&&!fg.QualifyPresentSource(&chain)&&!fg.QualifyPresentReceipt(oldTicket,S_OK));
   destroyAvailable=false;
   assert(!fg.Shutdown()&&destroyCalls==1&&!fg.CanRestoreRetainedSwapchain());
  }else{
   destroyAvailable=mode!="pre-destroy-rejected";
   State::Instance().isShuttingDown=mode=="pre-destroy-skipped";
   menuCleanupResult=mode=="pre-destroy-menu"?-1:0;
   assert(!(mode=="pre-destroy-menu"?fg.Shutdown():fg.DestroySwapchainContext())&&destroyCalls==0);
   const auto resumedSource=fg.QualifyPresentSource(&chain);
   if(!resumedSource||fg._publishedCapacity!=5||fg._acceptedInterpolations!=3){std::cerr<<"unattempted Destroy must preserve source identity and applied capacity\n";return 1;}
   assert(resumedSource.owner==oldSource.owner&&resumedSource.epoch!=oldSource.epoch&&chain.refs==1);
   assert(fg._requestedInterpolations==4&&fg._capacityReady&&fg._initializedReversedDepth&&fg._slInputFlagsKnown);
   assert(!fg.QualifyPresentReceipt(oldTicket,S_OK));
   assert(fg.CanRestoreRetainedSwapchain()==!State::Instance().isShuttingDown);
   fg._preparedFrame={resumedSource.epoch,16,0,28};fg._presentPrepared=true;
   assert(fg.QualifyPresentReceipt(fg.CapturePresentTicket(resumedSource),S_OK));
   assert(!fg.QualifyPresentReceipt(oldTicket,S_OK));
  }
 }else if(mode=="status-generation-reset"){
  const auto previous=fg._streamlineStatusGeneration.load();fg.ResetPublishedState();
  assert(fg._streamlineStatusGeneration.load()!=previous);
  assert(createCalls==0&&attachCalls==0&&initCalls==0);
 }else if(mode=="status-generation-create"){
  const auto previous=fg._streamlineStatusGeneration.load();assert(fg.CreateSwapchainContext(&device));
  assert(fg._streamlineStatusGeneration.load()!=previous);assert(createCalls==1);
 }else if(mode.starts_with("success")){
  assert(start());assert(start());assert(createCalls==1&&attachCalls==1&&initCalls==2&&published==2);
  assert(fg.Shutdown());assert(!fg._swapChainContext&&releaseCalls==1);
 }else if(mode=="create-failed"||mode=="create-null"){
  createResult=mode=="create-failed"?-1:0;nullCreate=mode=="create-null";
  assert(!fg.CreateSwapchainContext(&device));
  assert(!fg._swapChainContext&&!fg._swapChainContextReady&&acquireCalls==0&&attachCalls==0&&destroyCalls==0&&releaseCalls==0);
  createResult=0;nullCreate=false;assert(fg.CreateSwapchainContext(&device));
  assert(createCalls==2&&attachCalls==1);assert(fg.DestroySwapchainContext()&&releaseCalls==1);
 }else if(mode=="acquire-cleanup-failed"){
  noXell=true;destroyResult=-1;assert(!fg.CreateSwapchainContext(&device));
  assert(fg._swapChainContext&&destroyCalls==1&&releaseCalls==0);
  destroyResult=0;noXell=false;assert(fg.CreateSwapchainContext(&device));
  assert(createCalls==2&&releaseCalls==0&&attachCalls==1);
  assert(fg.DestroySwapchainContext()&&releaseCalls==1);
 }else if(mode.starts_with("acquire")||mode.starts_with("attach")){
  noXell=mode.starts_with("acquire");attachResult=noXell?0:1;
  assert(!start());assert(initCalls==0&&published==0);assert(!fg._swapChainContext);assert(destroyCalls==1&&releaseCalls==(noXell?0:1));
  const auto diagnostic=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1);
  assert(diagnostic.issue==Lemmylevni::Telemetry::Issue::XeLlInitialization);
  assert(diagnostic.xell==Lemmylevni::Telemetry::Health::Failed&&!diagnostic.accepted&&!diagnostic.capacity);
  assert(!diagnostic.generatedFrames.known&&!diagnostic.displayedFps.known);
  noXell=false;attachResult=0;assert(start());assert(createCalls==2&&initCalls==1&&published==1);
 }else if(mode.starts_with("cleanup-shutdown")){
  attachResult=1;destroyResult=-1;assert(!start());auto retained=fg._swapChainContext;assert(retained);
  const auto before=createCalls;State::Instance().isShuttingDown=true;destroyResult=0;attachResult=0;
  assert(!start());assert(fg._swapChainContext==retained&&createCalls==before&&initCalls==0&&releaseCalls==0);
 }else if(mode.starts_with("cleanup-fail")){
  attachResult=1;destroyResult=-1;assert(!start());assert(fg._swapChainContext&&initCalls==0);
  auto retained=fg._swapChainContext;const auto before=createCalls;
  attachResult=0;assert(!start());assert(fg._swapChainContext==retained&&createCalls==before&&initCalls==0&&releaseCalls==0);
  destroyResult=0;assert(start());assert(createCalls==2&&initCalls==1&&releaseCalls==1);
 }else if(mode=="shutdown"){
  assert(start());auto retained=fg._swapChainContext;destroyResult=-1;assert(!fg.Shutdown());assert(fg._swapChainContext==retained&&releaseCalls==0);
  destroyResult=0;assert(fg.Shutdown());assert(!fg._swapChainContext&&releaseCalls==1);
 }else if(mode=="shutdown-menu-timeout"||mode=="shutdown-menu-device-removed"){
  assert(start());const auto context=fg._swapChainContext,alias=fg._fgContext,chain=fg._swapChain;
  menuCleanupResult=mode=="shutdown-menu-timeout"?-1:-2;
  assert(!fg.Shutdown());
  assert(menuCleanupCalls==1&&fg._swapChainContext==context&&fg._fgContext==alias&&fg._swapChain==chain);
  assert(destroyCalls==0&&releaseCalls==0&&objectsCalls==0&&!fg._shutdownInProgress.load());
  menuCleanupResult=0;assert(fg.Shutdown());
  assert(menuCleanupCalls==2&&!fg._swapChainContext&&!fg._fgContext&&!fg._swapChain);
  assert(destroyCalls==1&&releaseCalls==1&&objectsCalls==1);
 }else if(mode=="provider-failed"){
  providerReady=false;assert(!start());assert(createCalls==0&&initCalls==0);
  const auto diagnostic=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1);
  assert(diagnostic.issue==Lemmylevni::Telemetry::Issue::XeFgInitialization);
  assert(!diagnostic.accepted&&!diagnostic.capacity&&!diagnostic.generatedFrames.known);
 }else if(mode.starts_with("init-failed")||mode.starts_with("pointer-failed")){
  initResult=mode.starts_with("init-failed")?1:0;ptrResult=mode.starts_with("pointer-failed")?1:0;
  assert(!start());assert(published==0);
  auto diagnostic=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1);
  assert(diagnostic.issue==Lemmylevni::Telemetry::Issue::XeFgInitialization&&!diagnostic.accepted&&!diagnostic.capacity);
  assert(fg.DestroySwapchainContext());
  diagnostic=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1);
  assert(diagnostic.issue==Lemmylevni::Telemetry::Issue::XeFgInitialization);
  initResult=ptrResult=0;assert(start());
  assert(Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1).issue==Lemmylevni::Telemetry::Issue::None);
 }else if(mode=="failure-survives-cleanup"){
  providerReady=false;assert(!start());assert(fg.DestroySwapchainContext());
  const auto diagnostic=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1);
  assert(diagnostic.issue==Lemmylevni::Telemetry::Issue::XeFgInitialization);
  providerReady=true;assert(start());
  assert(Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(1).issue==Lemmylevni::Telemetry::Issue::None);
 }else return 2;
 std::cout<<"PASS production XeFG lifecycle "<<mode<<'\n';
}
'''
unit=a.out/'lifecycle.cpp';binary=a.out/'lifecycle';unit.write_text(stub+bodies+main)
commands=[('compile',['c++','-include',str(a.repo/'OptiScaler/framegen/xefg/XeFGPresentObservation.h'), '-include', str(a.repo/'OptiScaler/framegen/xefg/XeFGCutContinuity.h'), '-include', str(a.repo/'OptiScaler/misc/StageTiming103.h'),'-std=c++20','-O0','-g','-fsanitize=undefined',str(unit),'-o',str(binary)])]+[(s,[str(binary),s]) for s in ['create-failed','create-null','acquire-cleanup-failed','public-window-quarantined','public-window-inflight','public-preserve','public-native0','public-native1','public-inflight','restore-alias','destroy-during-startup','uncertain-direct','uncertain-factory0','uncertain-factory1','uncertain-binding','pre-destroy-rejected','pre-destroy-skipped','pre-destroy-menu','destroy-warning','destroy-error-sticky','status-generation-reset','status-generation-create','success0','success1','acquire0','acquire1','attach0','attach1','cleanup-fail0','cleanup-fail1','cleanup-shutdown0','cleanup-shutdown1','shutdown','shutdown-menu-timeout','shutdown-menu-device-removed','provider-failed','init-failed0','init-failed1','pointer-failed0','pointer-failed1','failure-survives-cleanup']]
records=[]
for name,cmd in commands:
 r=subprocess.run(cmd,capture_output=True,text=True);(a.out/(name+'.log')).write_text(r.stdout+r.stderr);records.append({'name':name,'exit_code':r.returncode});print(name,r.returncode,flush=True)
 if name=='compile' and r.returncode:break
(a.out/'results.json').write_text(json.dumps({'commands':records,'production_bodies_sha256':hashlib.sha256(bodies.encode()).hexdigest(),'gpu_tested':False},indent=2))
raise SystemExit(int(any(r['exit_code'] for r in records)))
