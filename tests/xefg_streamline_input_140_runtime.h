#pragma once
#include <cassert>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstring>
#include <iostream>
#include <memory>
#include <functional>
#include <thread>
#include <condition_variable>
#include <shared_mutex>
#include "external/streamline/sl_core_types.h"
#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"
#include "OptiScaler/inputs/FG/StreamlineProjection.h"
#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#define LOG_INFO(...) ((void)0)
#define BUFFER_COUNT 4
#define FAILED(x) ((x)<0)
using UINT=unsigned;using UINT64=uint64_t;using D3D12_RESOURCE_STATES=uint32_t;
enum DXGI_FORMAT{DXGI_FORMAT_R32_FLOAT,DXGI_FORMAT_R32_TYPELESS,DXGI_FORMAT_D32_FLOAT,DXGI_FORMAT_R24G8_TYPELESS,DXGI_FORMAT_D24_UNORM_S8_UINT,DXGI_FORMAT_R16_UNORM,DXGI_FORMAT_D16_UNORM,DXGI_FORMAT_R16G16_FLOAT,DXGI_FORMAT_R32G32_FLOAT,DXGI_FORMAT_R16G16_SNORM,DXGI_FORMAT_R8G8B8A8_UNORM,DXGI_FORMAT_B8G8R8A8_UNORM,DXGI_FORMAT_R10G10B10A2_UNORM,DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_UNKNOWN,DXGI_FORMAT_R16_TYPELESS};
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=3;
struct D3D12_RESOURCE_DESC{uint64_t Width=2048,Alignment=0;uint32_t Height=1200;int Dimension=3,DepthOrArraySize=1,MipLevels=1,Flags=0,Layout=0;struct {int Count=1;}SampleDesc;DXGI_FORMAT Format=DXGI_FORMAT_R32_FLOAT;};
#include "tests/sl_native103_gpu.h"
struct DXGI_SWAP_CHAIN_DESC{struct {uint32_t Width=1920,Height=1080;DXGI_FORMAT Format=DXGI_FORMAT_R8G8B8A8_UNORM;}BufferDesc;};
struct Swap:IUnknown {
 Swap(){assert(FrameLifecycle::Owners().Claim(reinterpret_cast<uintptr_t>(this),77,1));}
 ~Swap(){FrameLifecycle::Owners().Remove(reinterpret_cast<uintptr_t>(this),77);}
 ID3D12Resource* backbuffer=nullptr;
 UINT GetCurrentBackBufferIndex(){return 0;}
 HRESULT GetBuffer(UINT,void*,void** out){*out=backbuffer;if(backbuffer)backbuffer->AddRef();return backbuffer?S_OK:E_FAIL;}
 uint64_t owner=77,generation=1,nativeIdentity=77;DXGI_FORMAT format=DXGI_FORMAT_R8G8B8A8_UNORM;int GetDesc(DXGI_SWAP_CHAIN_DESC* d){*d={};d->BufferDesc.Format=format;return 0;}};
using IDXGISwapChain=Swap;
using IDXGISwapChain3=Swap;
#include "tests/native_debug103_boundary.h"
struct OwnedMutex{std::mutex mu;std::atomic<uint32_t> owner{0};bool try_lock(uint32_t n){if(owner.load()!=0 || !mu.try_lock())return false;owner=n;return true;}void lock(uint32_t n){mu.lock();owner=n;}void unlockThis(uint32_t){owner=0;mu.unlock();}uint32_t getOwner(){return owner;}};
struct OwnedTryLockGuard{OwnedMutex& m;bool held;uint32_t id;OwnedTryLockGuard(OwnedMutex& x,uint32_t i):m(x),held(m.try_lock(i)),id(i){}~OwnedTryLockGuard(){if(held)m.unlockThis(id);}explicit operator bool(){return held;}};
enum class API{DX12,Vulkan};enum class FGInput{DLSSG,Upscaler,NvngxFG};enum class FGOutput{XeFG,FSRFG};enum class SwapchainInteropApi{None,Dx9wDx12};
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};enum class FG_ResourceValidity{ValidNow,UntilPresent};
namespace FG_Flags {constexpr unsigned InvertedDepth=1,JitteredMVs=2,DisplayResolutionMVs=4,Async=8,InfiniteDepth=16;}
struct FG_Constants{unsigned flags=0;};
struct Dx12Resource {FG_ResourceType type{};ID3D12Resource* resource=nullptr;ID3D12GraphicsCommandList* cmdList=nullptr;uint32_t left=0,top=0,height=0;uint64_t width=0;int frameIndex=0;D3D12_RESOURCE_STATES state=0;FG_ResourceValidity validity{};FrameLifecycle::ResourceReceipt receipt{};bool nativeGameHudless=false;uint64_t nativeHudlessFrame=0,nativeHudlessSource=0,nativeHudlessGeneration=0;};
struct Opt{bool value=false,explicitValue=true;bool value_or_default(){return value;}bool has_value(){return explicitValue;}};
struct Config{Opt FGUseMutexForSwapchain{true},FGXeFGDepthInverted,FGXeFGJitteredMV,FGXeFGHighResMV,FGAsync,FGDisableHudless,FGDisableUI,FGDepthValidNow,FGVelocityValidNow,FGHudlessValidNow,FGDrawUIOverFG,FGOnlyAcceptFirstHudless;bool enabled=true,follows=true;static Config* Instance(){static Config c;return &c;}bool IsFGEnabled(){return enabled;}bool FGFollowsGame(){return follows;}};
struct XeFG_Dx12{
 bool resizeReady103=true;unsigned resizeChecks103=0;
 bool PrepareForResize103(){++resizeChecks103;return resizeReady103;}
 virtual ~XeFG_Dx12()=default;OwnedMutex Mutex;uint64_t serial=0,epoch=1,contextGeneration=1,statusGeneration=1;uint32_t highWatermark=0;bool ownerKnown=true,active=true,failResource=false;int presents=0,starts=0;float scaleX=0,scaleY=0;int constantsIndex=-1;uint32_t rectWidth=0,rectHeight=0,rectLeft=0,rectTop=0;bool infinite=false;std::vector<Dx12Resource> tagged;std::optional<xefg::FrameKey> bound;std::array<std::optional<xefg::FrameKey>,BUFFER_COUNT> bindings{};
 struct Source{uintptr_t owner=0;uint64_t epoch=0;explicit operator bool()const{return owner&&epoch;}};
 Source QualifyPresentSource(Swap* s){return s&&ownerKnown?Source{s->owner,epoch}:Source{};}
 uint64_t StartNewFrame(bool=false){++starts;return ++serial;}uint64_t FrameCount(){return serial;}
 std::optional<xefg::FrameKey> BindSourceFrame(uint64_t s,uint32_t id){bound=xefg::FrameKey{epoch,s,static_cast<unsigned>(s%4),id};bindings[s%BUFFER_COUNT]=bound;return bound;}
 uint64_t SdkContextGeneration(){return contextGeneration;}
 uint64_t StreamlineStatusGeneration()const{return statusGeneration;}
 std::optional<uint32_t> UsedSdkIdWatermark(){return ownerKnown?std::optional(highWatermark):std::nullopt;}
 bool MatchesStreamlineConventions(bool reversed,bool jittered,bool highRes){return !reversed&&!jittered&&!highRes;}
 void EvaluateStateUnderLock(void*,FG_Constants&){}bool IsActive(){return active;}bool IsPaused(){return false;}void Activate(){active=true;}
 bool SetResourceForFrame(xefg::FrameKey key,Dx12Resource* resource){assert(key.ringIndex<BUFFER_COUNT && bindings[key.ringIndex] && *bindings[key.ringIndex]==key);tagged.push_back(*resource);highWatermark=std::max(highWatermark,key.sdkId);return !failResource;}
 bool SetSourceInfiniteDepth(xefg::FrameKey key,bool value){assert(key.ringIndex<BUFFER_COUNT && bindings[key.ringIndex] && *bindings[key.ringIndex]==key);infinite=value;return true;}
 bool Present(){++presents;return true;}bool Present(xefg::FrameKey key){assert(key.ringIndex<BUFFER_COUNT && bindings[key.ringIndex] && *bindings[key.ringIndex]==key);++presents;return true;}
 ID3D12CommandQueue* queueOverride=nullptr;
 ID3D12CommandQueue* GetCommandQueue(){return queueOverride?queueOverride:TestQueue103(21);}
 void SetInterpolationRect(uint32_t w,uint32_t h,int i){constantsIndex=i;rectWidth=w;rectHeight=h;}void SetInterpolationPos(uint32_t l,uint32_t t,int i){constantsIndex=i;rectLeft=l;rectTop=t;}
 void SetCameraValues(float,float,float,float,float,int i){constantsIndex=i;}void SetCameraData(float*,float*,float*,float*,int i){constantsIndex=i;}
 void SetJitter(float,float,int i){constantsIndex=i;}void SetMVScale(float x,float y,int i){scaleX=x;scaleY=y;constantsIndex=i;}
 void SetReset(bool,int i){constantsIndex=i;}void SetFrameTimeDelta(double,int i){constantsIndex=i;}
};
enum class GameQuirk{IgnoreTagsWithoutHudlessForFG,CyberpunkHudlessState};
struct Quirks{bool skip=false;bool operator[](GameQuirk){return skip;}bool operator&(GameQuirk){return false;}};
struct State{uint64_t fgLastFrame=0,dlssgLastFrame=0;bool GameDlssgBlocksOwnFG(){return false;}Quirks gameQuirks;API api=API::DX12;struct {int major=2;}streamlineVersion;FGInput activeFgInput=FGInput::DLSSG;FGOutput activeFgOutput=FGOutput::XeFG;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;XeFG_Dx12* currentFG=nullptr;Swap* currentFGSwapchain=nullptr;void* currentD3D12Device=nullptr;bool fgHudlessCompare=false;double lastFGFrameTime=16.6;static State& Instance(){static State s;return s;}};
namespace DlssNr::LegacyFrame{struct Source{uint64_t identity=0,generation=0;};inline Source SwapchainSource(Swap* s){return s?Source{s->nativeIdentity,s->generation}:Source{};}}
namespace XeFGProxy{inline bool uiEntryPoint=true;inline void* SetUiCompositionState(){return uiEntryPoint?reinterpret_cast<void*>(1):nullptr;}}
inline std::function<void()> legacyCallback;
class Sl_Inputs{public:struct ModernState;struct GlobalTagLease;using GlobalTagBatch=std::shared_ptr<GlobalTagLease>;GlobalTagBatch beginGlobalTags(uint32_t,bool=true,bool=true);bool reportLegacyResource(const sl::ResourceTag&,void*);std::shared_ptr<ModernState> _modern;std::atomic<sl::RenderAPI> _modernApi{sl::RenderAPI::eD3D12};sl::EngineType engineType=sl::EngineType::eUnreal;int legacyResources=0;Sl_Inputs();bool modernRoute()const;enum class InputStatus { Legacy, Waiting, Received, Prepared };InputStatus modernInputStatus()const;void selectModernViewport(uint32_t,bool);bool modernConstants(const sl::Constants&,uint32_t,uint32_t);bool modernResource(const sl::ResourceTag&,void*,std::optional<uint32_t>,uint32_t,const GlobalTagBatch& = {});void modernClear(std::optional<uint32_t>,uint32_t,const GlobalTagBatch& = {});void modernMarkPresent(uint32_t);bool modernPresent(XeFG_Dx12*);bool modernDebugPresent(XeFG_Dx12*,IDXGISwapChain*,bool);void modernEndPresent(XeFG_Dx12*,bool);bool modernBeforeResize(IUnknown*);void modernRetireContext(XeFG_Dx12*,uint64_t);std::optional<FrameLifecycle::FrameBundle> modernFrameBundle()const;void modernSkipPresent(XeFG_Dx12*);bool reportResource(const sl::ResourceTag&,void*,std::optional<uint32_t>){++legacyResources;if(legacyCallback)legacyCallback();return true;}};

inline void FinishNativePresent103(Sl_Inputs& input,XeFG_Dx12& fg){input.modernEndPresent(&fg,true);CompleteTestGpu103();}
