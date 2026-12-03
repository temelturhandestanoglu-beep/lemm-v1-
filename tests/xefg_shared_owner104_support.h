// Provider, rendering and telemetry boundaries only. The lifecycle, wrapper,
// source qualification and full FGPresent implementation are inserted verbatim.
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include "OptiScaler/hooks/PresentRecursion.h"
#include <deque>
using ULONGLONG=unsigned long long;
constexpr UINT DXGI_PRESENT_ALLOW_TEARING=512;
enum class FGOutput {NoFG,XeFG,DLSSG,FSRFG};
enum class FGInput {Upscaler,FSRFG,FSRFG30};
enum class FGNvngxReplacement {Daniel,Other};
enum class SwapchainInteropApi {None,Dx11wDx12};
enum class GameEngineType {Other,Unity};
enum class API {DX12};
struct DetailedGpuTime {const char* name;double value;bool inherited;};
namespace sl {enum class Result {eOk,eErrorReflexAPI};enum class PCLMarker {ePresentStart,ePresentEnd};struct FrameToken{};}
namespace fg {struct FinalImageHistory {
 struct Ticket{};Ticket Capture(std::uint64_t,unsigned){return {};}
 void Acknowledge(Ticket,bool,HRESULT){}
};}
struct IFeature {
 virtual ~IFeature()=default;::API Api(){return API::DX12;}bool IsWithDx12(){return false;}
 std::optional<double> ReadUpscalerTime(ID3D12CommandQueue*){return {};}
 template<class T>void ReadDetailedGpuTimes(T*,std::vector<DetailedGpuTime>&){}
};
struct IFeature_Dx11:IFeature {std::optional<double> ReadUpscalerTime(ID3D11DeviceContext*){return {};}};
namespace PresentTest {
 inline std::function<void()> modernEnd, status, suppress;
 inline bool safe=true;
 inline std::atomic<unsigned> marked=0, latencyStarts=0, admissions=0;
}
struct IFGFeature {
 OwnedMutex Mutex;virtual ~IFGFeature()=default;
 struct Generation {unsigned Get()const{return 1;}} streamlineInputGeneration;
 bool active=true,paused=false;
 bool IsActive()const{return active;}bool IsPaused()const{return paused;}
 unsigned GetInterpolatedFrameCount()const{return 1;}
 unsigned FrameCount()const{return 17;}
 std::optional<double> ReadGpuTime(ID3D12CommandQueue*){return {};}
 const char* Name(){return "boundary";}
 ID3D12CommandQueue* GetCommandQueue(){return nullptr;}
 virtual void* SwapchainContext(){return nullptr;}
 bool Present(){return true;}
 unsigned LastDispatchedFrame(){return 17;}
 fg::FinalImageHistory history;fg::FinalImageHistory& FinalImageHistory(){return history;}
};
struct IFGFeature_Dx12:IFGFeature {bool SubmitPendingUI(){return true;}};
constexpr unsigned BUFFER_COUNT=3;
using xefg_swapchain_handle_t=void*;using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0,XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3,
 XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES=1;
struct xefg_swapchain_present_status_t {bool isFrameGenEnabled=false;int frameGenResult=0;unsigned framesPresented=0;};
struct XeFG_Dx12:IFGFeature_Dx12 {
 IDXGISwapChain* _swapChain=nullptr;void* _swapChainContext=this;bool _swapChainContextReady=true;
 std::atomic<bool> _swapchainDestroyUncertain{false};
 std::atomic<std::uint64_t> _sdkContextGeneration{1},_admissionEpoch{1};
 std::atomic<std::uintptr_t> _presentOwnerIdentity{0};
 struct PresentSource {std::uintptr_t owner=0;std::uint64_t epoch=0;bool foreign=false;
  explicit operator bool()const{return owner!=0&&epoch!=0;}};
 static std::uintptr_t PresentOwnerIdentity(IUnknown*);
 PresentSource QualifyPresentSource(IDXGISwapChain*)const;
 @NATIVEKEY@
 @SDKENTRYKEY@
 @SDKENTRY@
 std::uint64_t SdkContextGeneration()const{return _sdkContextGeneration;}
 struct FrameKey {std::uint64_t sourceSerial=1;unsigned ringIndex=0,sdkId=1;};
 struct PresentTicket {struct {bool generationEnabled=true;int acceptedInterpolations=1;}sample;FrameKey frame;bool prepared=true;};
 xefg::GenerationAccess access;auto GenerationAccess(){return &access;}
 xefg::PresentObservation observation;auto Observation(){return &observation;}
 bool PresentSafe(bool)const{return PresentTest::safe;}
 void SkipPresentAdmission(){}void BeginPresentAdmission(){++PresentTest::admissions;}void SuppressAdmission(){if(PresentTest::suppress)PresentTest::suppress();}
 unsigned RequestedInterpolationCount()const{return 1;}unsigned AcceptedInterpolationCount()const{return 1;}
 void* SwapchainContext()override{return _swapChainContext;}
 PresentTicket CapturePresentTicket(PresentSource){return {};}
 std::optional<FrameKey> AcceptedSourceFrame(){return FrameKey{};}
 bool QualifyPresentReceipt(PresentTicket,HRESULT){return true;}
 bool PublishPresentStatus(PresentTicket,HRESULT,int,xefg_swapchain_present_status_t){return true;}
 void PublishTelemetryPresent(PresentTicket,HRESULT,int,xefg_swapchain_present_status_t){}
 void AcknowledgeFinalImage(PresentTicket,HRESULT,bool){}
};
namespace PresentedRate {struct PresentScope{void End(){}};}
struct DLSSG_Dx12:IFGFeature_Dx12 {
 bool PresentWithToken(sl::FrameToken*&){return true;}
 PresentedRate::PresentScope BeginPresentObservation(){return {};}
 bool HostGuidePresentSafe()const{return true;}
 void ObservePresent(bool,PresentedRate::PresentScope*){}
};
template<class T>struct Setting {T stored{};T value_or_default()const{return stored;}};
struct Config {
 Setting<bool> FGUseMutexForSwapchain{false},FGDLSSGUseGamesReflexMarkers{false},SimulateWaitableObject{false},
 DlssNrPresent{false},ForceXeLL{false},FGXeFGDynamicMFG{false},ShowFps{false},NrDx12OrderedGuides{false};
 std::optional<bool> ForceVsync;Setting<unsigned> VsyncInterval{1};Setting<float> FramerateLimit{0};
 static Config* Instance(){static Config c;return &c;}
};
struct State {
 FGOutput activeFgOutput=FGOutput::XeFG;FGInput activeFgInput=FGInput::Upscaler;
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Other;
 IFGFeature* currentFG=nullptr;IDXGISwapChain* currentFGSwapchain=nullptr;IFeature* currentFeature=nullptr;
 bool reflexLimitsFps=true,isShuttingDown=false,rtssReflexInjection=false,SCAllowTearing=false,realExclusiveFullscreen=false;
 SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;GameEngineType gameEngine=GameEngineType::Other;
 ID3D12Device* currentD3D12Device=nullptr;ID3D11Device* currentD3D11Device=nullptr;
 ID3D12CommandQueue* currentCommandQueue=nullptr;
 unsigned fgLastFrame=0,dlssgDetectedInterpolationCount=0;
 double lastFGFrameTime=0,lastFGPresentMs=0;
 std::vector<DetailedGpuTime> detailedGpuTimes;std::deque<double> upscaleTimes{0};std::mutex frameTimeMutex;
 std::atomic<float> xefgPresentedAvg{0};std::atomic<double> xefgPresentedStampMs{0};
 struct SL {
  bool modernRoute(){return false;}bool modernPresent(XeFG_Dx12*){return true;}
  void modernSkipPresent(XeFG_Dx12*){}void modernDebugPresent(XeFG_Dx12*,IDXGISwapChain*,bool){}
  void modernEndPresent(XeFG_Dx12*,bool){if(PresentTest::modernEnd)PresentTest::modernEnd();}
 }slFGInputs;
 static State& Instance(){static State s;return s;}
};
namespace TvCadence {
 struct Rate {std::uint64_t numerator=0,denominator=0;};
 struct Input {bool native2x=false,dynamic=false,forceVsync=false,tearing=false,external=false,generationBypassed=false;
  unsigned syncInterval=0,width=0,height=0;float explicitCap=0;Rate display;
  std::array<unsigned,3> outputIdentity{};};
}
namespace InputCommon {
 void mark_present_start(IUnknown*){++PresentTest::marked;}
 std::uint64_t begin_tv_cadence(TvCadence::Input,std::uintptr_t,std::uint64_t){return 0;}
 bool tv_cadence_owns_cap(){return false;}void end_tv_cadence(std::uint64_t,bool){}
 void fg_game_present(ID3D12CommandQueue*,bool,unsigned){}
 struct XeFGBatchStatusTicket{};XeFGBatchStatusTicket capture_xefg_batch_status(unsigned){return {};}
 void xefg_present_status(XeFGBatchStatusTicket,unsigned){}
}
namespace Util {
 struct DisplayCadence {std::uint64_t numerator=60,denominator=1;struct {unsigned LowPart=0;int HighPart=0;}adapterLuid;unsigned targetId=0;};
 std::optional<DisplayCadence> GetActiveDisplayCadence(IDXGISwapChain*,HWND){return {};}
 bool IsDx9BridgeHost(){return false;}void GetDeviceRemovedReason(ID3D12Device*){}
}
namespace MenuOverlayDx {
 void DiscardFrameGenerationTiming(){}void FinalImageFrameGen(IDXGISwapChain*,IFGFeature*){}
 void FrameGenerationPresent(){}
}
namespace AmdPresentExperimental {struct FinalImageGuideReadScope{explicit FinalImageGuideReadScope(bool){}};}
namespace DlssNr::Backend {inline bool PresentWorkRequested(){return false;}}
namespace DlssNr::LegacyFrame {
 struct SourceStamp {std::uintptr_t identity=0;bool operator==(const SourceStamp&)const=default;};
 SourceStamp SwapchainSource(IDXGISwapChain* p){return {FrameLifecycle::Dx12::Identity(p)};}
}
namespace MenuOverlayDx {void FrameGenerationReturned(DlssNr::LegacyFrame::SourceStamp){}}
namespace LegacyLatency {void PresentStart(){++PresentTest::latencyStarts;}void PresentEnd(bool){}}
namespace ResTrack_Dx12 {void ClearPossibleHudless(){}}
namespace Hudfix_Dx12 {void PresentStart(){}void PresentEnd(){}}
inline void ffxPresentCallback(){}namespace FSR3FG {void ffxPresentCallback(){}}
struct ScopedOptiScalerReflex{};
namespace ReflexHooks {bool gameIsSendingMarkers(){return false;}}
struct StreamlineProxy {
 static auto PCLSetMarker(){return static_cast<sl::Result(*)(sl::PCLMarker,const sl::FrameToken&)>(nullptr);}
 static auto GetNewFrameToken(){return static_cast<sl::Result(*)(sl::FrameToken*&,const uint32_t*)>(nullptr);}
 static auto ReflexSleep(){return static_cast<sl::Result(*)(const sl::FrameToken&)>(nullptr);}
};
namespace XeFGProxy {
 int status(void*,xefg_swapchain_present_status_t*){PresentTest::status();return XEFG_SWAPCHAIN_RESULT_SUCCESS;}
 auto GetLastPresentStatus(){return PresentTest::status ? status : nullptr;}
}
namespace Lemmylevni::Diagnostics::Frame103 {
 void Request(unsigned,ID3D12CommandQueue*){}
 struct Call {Call(std::uintptr_t,UINT,const char*){}void Finish(HRESULT){}};
}
namespace Lemmylevni::Telemetry::FrameDrop {
 struct PublishedType {bool Enabled(){return false;}};inline PublishedType Published;
 struct SdkType {struct Row {std::uintptr_t context;std::uint64_t source;double stamp;int frames,result;bool qualified;};
  void Publish(Row){}};inline SdkType Sdk;
}
inline bool RtssLoaded(){return false;}
inline ULONGLONG GetTickCount64(){return 0;}
inline void* _semaphore=nullptr;inline void ReleaseSemaphore(void*,int,void*){}
inline std::shared_mutex _resizeMutex;inline double _lastFGFrameTime=0;
enum class DlssgSourceMatch {Owner,Foreign,Unknown};
struct GuideFormatState {struct NativeMask{};};
template<class Current>DlssgSourceMatch MatchDlssgSource(IUnknown*,IUnknown*,Current){return DlssgSourceMatch::Owner;}
template<class Forward>HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,const void* =nullptr,bool=false){return forward();}
inline bool IsActiveFGSwapchain(IDXGISwapChain* p){return p==State::Instance().currentFGSwapchain;}
inline HRESULT o_FGSCPresent(IDXGISwapChain* p,UINT s,UINT f){return p->Present(s,f);}
inline HRESULT o_FGSCPresent1(IDXGISwapChain1* p,UINT s,UINT f,const DXGI_PRESENT_PARAMETERS* args){return p->Present1(s,f,args);}
struct FGHooks {
 static HRESULT FGPresent(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
 static HRESULT hkFGPresent(IDXGISwapChain*,UINT,UINT);
 static HRESULT hkFGPresent1(IDXGISwapChain1*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
};
