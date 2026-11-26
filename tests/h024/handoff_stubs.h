// CPU boundary doubles only. Ownership, receipts, timeline and Capture execute
// from the selected production source in test_handoff.py.
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <functional>
#include <future>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#include <cmath>
#include "LegacyFrameClock.h"
#include "ExternalNrFfxPolicy.h"

using UINT=unsigned;using UINT64=uint64_t;using DWORD=unsigned;using ULONGLONG=uint64_t;
using HRESULT=int;
constexpr HRESULT S_OK=0;
inline bool SUCCEEDED(HRESULT hr){return hr>=0;}
inline bool FAILED(HRESULT hr){return hr<0;}
#define IID_PPV_ARGS(value) (value)
enum {D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_COMMAND_LIST_TYPE_COMPUTE=1,D3D12_RESOURCE_DIMENSION_TEXTURE2D=3};
enum D3D12_RESOURCE_STATES : unsigned {D3D12_RESOURCE_STATE_COMMON=0,
 D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2,
 D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=4,D3D12_RESOURCE_STATE_COPY_DEST=8,
 D3D12_RESOURCE_STATE_GENERIC_READ=16};
inline D3D12_RESOURCE_STATES operator|(D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b){return D3D12_RESOURCE_STATES(unsigned(a)|unsigned(b));}
struct IUnknown{std::atomic<int> refs{1};virtual ~IUnknown()=default;void AddRef(){++refs;}void Release(){--refs;}};
namespace Microsoft::WRL {
template<class T> class ComPtr {
 T* p=nullptr;
public:
 ComPtr()=default;ComPtr(T* value):p(value){if(p)p->AddRef();}
 ComPtr(const ComPtr& value):ComPtr(value.p){}
 template<class U> ComPtr(const ComPtr<U>& value):ComPtr(value.Get()){}
 ComPtr(ComPtr&& value)noexcept:p(std::exchange(value.p,nullptr)){}
 ~ComPtr(){Reset();}
 ComPtr& operator=(const ComPtr& value){if(p!=value.p){Reset();p=value.p;if(p)p->AddRef();}return *this;}
 ComPtr& operator=(ComPtr&& value)noexcept{if(this!=&value){Reset();p=std::exchange(value.p,nullptr);}return *this;}
 ComPtr& operator=(T* value){return *this=ComPtr(value);}
 void Reset(){if(auto old=std::exchange(p,nullptr))old->Release();}
 T* Get()const{return p;}T* operator->()const{return p;}explicit operator bool()const{return p!=nullptr;}
};
}
using Microsoft::WRL::ComPtr;
struct ID3D12Device: IUnknown {};
struct ID3D12CommandList: IUnknown{};
inline std::function<void()> commandDeviceHook;
struct ID3D12GraphicsCommandList:ID3D12CommandList {
 ID3D12Device* device=nullptr;
 bool resetObserved=false;
 unsigned GetType(){return D3D12_COMMAND_LIST_TYPE_DIRECT;}
 HRESULT GetDevice(ComPtr<ID3D12Device>* out){if(commandDeviceHook)commandDeviceHook();*out=device;return S_OK;}
};
struct ID3D12Resource: IUnknown {
 ID3D12Device* device=nullptr;
 struct Desc {unsigned Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;struct {unsigned Count=1;}SampleDesc;UINT64 Width=1920;UINT Height=1080;}desc;
 Desc GetDesc(){return desc;}
 HRESULT GetDevice(ComPtr<ID3D12Device>* out){*out=device;return S_OK;}
};
struct ID3D12Fence:IUnknown {UINT64 completed=0;UINT64 GetCompletedValue(){return completed;}};
struct ID3D12CommandQueue:IUnknown {
 struct Desc{unsigned Type=D3D12_COMMAND_LIST_TYPE_DIRECT;}desc;
 Desc GetDesc(){return desc;}
 UINT64 signaled=0;
 HRESULT Signal(ID3D12Fence*,UINT64 value){signaled=value;return S_OK;}
};
inline thread_local DWORD sourceThread=101;
inline DWORD GetCurrentThreadId(){return sourceThread;}
inline ULONGLONG GetTickCount64(){return 100;}
inline std::function<void(uint32_t)> sleepHook;
constexpr unsigned BUFFER_COUNT=3;
enum class FG_ResourceType {Depth,Velocity};
enum class FG_ResourceValidity {ValidButMakeCopy};
enum class FG_Flags:unsigned {InfiniteDepth=1};
inline unsigned& operator|=(unsigned& a,FG_Flags b){a|=unsigned(b);return a;}
struct FG_Constants {UINT displayWidth=0,displayHeight=0;unsigned flags=0;};
struct Dx12Resource {ID3D12GraphicsCommandList* cmdList=nullptr;ID3D12Resource* resource=nullptr;
 FG_ResourceType type{};D3D12_RESOURCE_STATES state{};UINT width=0,height=0;FG_ResourceValidity validity{};
 ID3D12Resource* GetResource(){return resource;}};
struct IFGFeature {
 virtual ~IFGFeature()=default;
 UINT64 _frameCount=0,_lastDispatchedFrame=0;bool _isActive=true;
 LegacyLatency::FrameIds<BUFFER_COUNT> _legacyLatencyIds;
 std::array<std::set<FG_ResourceType>,BUFFER_COUNT> _resourceReady;
 std::array<bool,BUFFER_COUNT> _waitingExecute{},_noUi{},_noDistortionField{},_noHudless{};
 OwnedMutex Mutex;
 UINT64 StartNewFrame(bool explicitFrameIdentity=false);
 UINT64 FrameCount()const{return _frameCount;}
 UINT GetIndex()const{return _frameCount%BUFFER_COUNT;}
 uint32_t ReserveLatencyFrameId(){return _legacyLatencyIds.ReserveNative(_frameCount+1);}
 uint32_t LatencyFrameId(UINT64 frame)const{return _legacyLatencyIds.Resolve(frame);}
 virtual void NewFrame(){}
 bool IsActive()const{return _isActive;}
 bool IsPaused()const{return false;}
 int deactivations=0;
 void Deactivate(){_isActive=false;++deactivations;}
};
struct IFGFeature_Dx12:IFGFeature {
 ID3D12CommandQueue* queue=nullptr;
 int evaluations=0,tags=0;
 bool failResourceTags=false;
 ID3D12Resource copyDepth,copyMotion;
 Dx12Resource storedDepth,storedMotion;
 ID3D12CommandQueue* GetCommandQueue(){return queue;}
 bool IsInvertedDepth(){return false;}bool IsJitteredMVs(){return false;}bool IsLowResMV(){return true;}
 void EvaluateStateUnderLock(ID3D12Device*,const FG_Constants&){++evaluations;_isActive=true;}
 void EvaluateState(ID3D12Device* device,const FG_Constants& c){OwnedLockGuard lock(Mutex,555);EvaluateStateUnderLock(device,c);}
 void SetCameraValues(float,float,float,float,float){}void SetFrameTimeDelta(float){}
 void SetMVScale(float,float){}void SetJitter(float,float){}void SetReset(unsigned){}void SetInterpolationRect(unsigned,unsigned){}
 bool SetResource(Dx12Resource* resource){
  if(!resource->cmdList->resetObserved)throw std::runtime_error("foreign copy recorded without Reset observation installed");
  ++tags;auto& stored=resource->type==FG_ResourceType::Depth?storedDepth:storedMotion;
  stored=*resource;stored.resource=resource->type==FG_ResourceType::Depth?&copyDepth:&copyMotion;return !failResourceTags;}
 Dx12Resource* GetResource(FG_ResourceType type,int){return type==FG_ResourceType::Depth?&storedDepth:&storedMotion;}
};
struct XeFG_Dx12:IFGFeature_Dx12 {};
namespace D3D12Hooks{inline void HookToCommandListLate(ID3D12GraphicsCommandList* list){list->resetObserved=true;}}
enum class SwapchainInteropApi {None,Dx11wDx12};
enum {FFX_API_RESOURCE_STATE_COMMON,FFX_API_RESOURCE_STATE_UNORDERED_ACCESS,FFX_API_RESOURCE_STATE_COMPUTE_READ,
 FFX_API_RESOURCE_STATE_PIXEL_READ,FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ,FFX_API_RESOURCE_STATE_COPY_SRC,
 FFX_API_RESOURCE_STATE_COPY_DEST,FFX_API_RESOURCE_STATE_GENERIC_READ};
enum {FFX_UPSCALE_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS=1,FFX_UPSCALE_ENABLE_DEPTH_INVERTED=2,
 FFX_UPSCALE_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION=4,FFX_UPSCALE_ENABLE_DEPTH_INFINITE=8};
enum {FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE=16,FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE=256,
 FFX_UPSCALE_FLAG_NON_LINEAR_COLOR_SRGB=2,FFX_UPSCALE_FLAG_NON_LINEAR_COLOR_PQ=4,
 DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709=7};
using ffxContext=void*;using ffxReturnCode_t=int;
constexpr int FFX_API_RETURN_OK=0,FFX_API_DISPATCH_DESC_TYPE_UPSCALE=7;
struct ffxDispatchDescHeader{unsigned type=FFX_API_DISPATCH_DESC_TYPE_UPSCALE;};
struct ffxDispatchDescUpscale:ffxDispatchDescHeader {
 void* commandList=nullptr;
 struct Size {UINT width=1920,height=1080;} upscaleSize,renderSize;
 struct Resource {void* resource=nullptr;uint32_t state=FFX_API_RESOURCE_STATE_COMMON;}depth,motionVectors,output,color;
 struct Pair{float x=1,y=1;}motionVectorScale,jitterOffset;
 float cameraFovAngleVertical=1,cameraNear=0.1,cameraFar=1000,viewSpaceToMetersFactor=1,frameTimeDelta=16.7;
 bool reset=false;
 float preExposure=1;uint32_t flags=0;
};
// This suite isolates native-FG handoff. H026's separate public-dispatch fixture
// exercises enabled Fast; these inactive boundaries preserve the original scope.
namespace DlssNr::Backend {enum class Kind{Daniel09};inline Kind ActiveKindFromConfig(){return Kind::Daniel09;}}
namespace DlssNr::NeuralHub09::Fast {
struct NativeDispatchBoundary {NativeDispatchBoundary(){}};
struct NativeDispatchTrace {unsigned createFlags,dispatchFlags;float preExposure;bool outputColorSpaceValid;int outputColorSpace;};
inline bool ObserveNativeDispatch(const NativeDispatchTrace&){return false;}
inline bool RequestedActive(){return false;}
inline bool AttachNativeQueue(ID3D12CommandQueue*){return false;}
inline void NoteNativeQueueUnavailable(){}
struct NativeScope {NativeScope(ID3D12Device*,ID3D12GraphicsCommandList*,ID3D12Resource*,unsigned,unsigned,bool,float,bool=true){}void Finish(bool){}};
}
// Deterministic scheduling at vendor/COM boundaries, never inside production locks.
struct Event {
 std::mutex mutex;std::condition_variable cv;bool set=false;
 void Signal(){std::lock_guard lock(mutex);set=true;cv.notify_all();}
 void Wait(){std::unique_lock lock(mutex);if(!cv.wait_for(lock,std::chrono::seconds(2),[&]{return set;}))
  throw std::runtime_error("handoff schedule timed out");}
};
