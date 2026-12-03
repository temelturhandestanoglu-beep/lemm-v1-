#!/usr/bin/env python3
"""CPU execution of production FSR admission, depth validation and image-copy branches.

The real Present call-site block, Frame FSR block, PrepareGuides depth admission,
Stage early exits and final FSR image-copy block are extracted without rewriting
conditions. D3D/SDK/NR and OS/logger calls are boundary doubles: this is not GPU execution.
The regression is a missing FSR-only caller admission; expectations are literal.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def between(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


def block(text, marker):
    first = text.index(marker)
    pos = text.index('{', first) + 1
    depth = 1
    while depth:
        depth += (text[pos] == '{') - (text[pos] == '}')
        pos += 1
    return text[first:pos]


def production():
    caller = (ROOT / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
    present = (ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    stage = (ROOT / 'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp').read_text()
    owned = (ROOT / 'OptiScaler/OwnedMutex.h').read_text()
    preparing = '        bool preparingMochizuki = false;'
    if preparing in present:
        neural = between(present, preparing, '        // No RenoDX composition here')
        # The extracted region ends before the normal Frame status publication.
        neural += '        (void)waitingMochizuki;\n'
    else:
        neural = between(present, '        const bool selectedNr=UpdateNr(', '        // No RenoDX composition here')
    return {
        'OWNED_MUTEX': owned[owned.index('class OwnedMutex'):],
        'GUIDE_RESET': block(present, '    bool ResetForNativeFg() const'),
        'CALLER': between(caller, '    const bool fgHookedPresenter =', '    // The game-facing DX11 swapchain'),
        'DEPTH': between(present, '        const bool cornerDepth=realDepth', '        ID3D12DescriptorHeap* heaps[]'),
        'FSR': between(present, '        struct FsrFinish{', '        const bool upscaled=upscaleLayout;'),
        'COPY': block(present, '            if (!modified && fsrApplied && !useLayers)'),
        'NEURAL_INIT': between(present, '        bool record=false;', '        Check(GuideProgress::Call(GuideDetail::AllocatorReset,'),
        'NEURAL': neural,
        'STAGE': between(stage, '        Finish(false); // a recording', '        const std::uint32_t flags ='),
        'STOPPED': block(present[present.index('    bool Frame(ID3D12Resource* back'):], '        if (stopped && !Resume())'),
        'WAIT': between(present, '        bool previousFrameReady=false;', '        const bool useLayers=neural'),
    }


FIXTURE = r'''
#include "framegen/xefg/XeFGRejectReport.h" // 1.1.6 G2
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <optional>
#include <shared_mutex>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include "diagnostics/HostProgress.h"
#include "dlssnr/backend/NrLiveSwitch.h"
namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;
#include "framegen/dlssg/OptionsProvider.h"
#include "framegen/StreamlineInputGeneration.h"
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "dlssnr/amd/GuideReadLease.h"
#include "framegen/FinalImageHistory.h"
#include "telemetry/FrameProvenance.h"
#include "telemetry/FramePacing.h"
#include "telemetry/LemmylevniMeasure.h"
#include "telemetry/NrContinuity.h"
#include "telemetry/FrameDropTrace.h"
using UINT = unsigned; using UINT64 = std::uint64_t;
using ULONGLONG = unsigned long long;
using D3D12_RESOURCE_STATES = unsigned;
constexpr int D3D12_RESOURCE_STATE_COMMON=0, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=1,
 D3D12_RESOURCE_STATE_COPY_SOURCE=2, D3D12_RESOURCE_STATE_COPY_DEST=3;
constexpr int DXGI_FORMAT_R8G8B8A8_UNORM=1, DXGI_FORMAT_B8G8R8A8_UNORM=2,
 DXGI_FORMAT_R10G10B10A2_UNORM=3, DXGI_FORMAT_R32_FLOAT=4;
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=2, E_FAIL=-1;
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=static_cast<std::int32_t>(0x887A000Au);
#define FAILED(x) ((x)<0)
#define IID_PPV_ARGS(x) (x)
template<class... Args> void Log(Args&&...){}
namespace magic_enum {template<class T>std::string_view enum_name(T){return {};}}
#define LOG_WARN(...) Log(__VA_ARGS__)
#define LOG_INFO(...) Log(__VA_ARGS__)
// Actual ownership classes; their Windows SysUtils include is the only omitted dependency.
// @OWNED_MUTEX@
void Check(int hr) { if (FAILED(hr)) throw std::runtime_error("boundary failure"); }
UINT64 GetTickCount64() { return 1; }
// OS and logging boundaries used by the unchanged ANR first-use diagnostic wrapper.
using DWORD=std::uint32_t;
DWORD lastError=0;
DWORD GetLastError(){return lastError;}
void SetLastError(DWORD value){lastError=value;}
DWORD GetCurrentThreadId(){return 1;}
namespace spdlog {
 struct logger {virtual ~logger()=default;template<class... A>void info(A&&...) {}};
 struct async_logger:logger {void flush(){}};
 std::shared_ptr<logger> default_logger(){return {};}
}
template<class T> struct Ptr {
 T* p=nullptr; Ptr()=default; Ptr(T* v):p(v){} T* Get()const{return p;}
 T* operator->()const{return p;} explicit operator bool()const{return p!=nullptr;}
 Ptr& operator=(T* v){p=v;return *this;}
};
template<class T> using ComPtr=Ptr<T>;
struct ID3D12Device{}; ID3D12Device deviceA, deviceB;
struct Desc {
 unsigned Dimension=2, Width=1920, Height=1080, Format=4;
 struct {unsigned Count=1, Quality=0;} SampleDesc;
 unsigned MipLevels=1, DepthOrArraySize=1;
};
struct ID3D12Resource {
 Desc desc{}; ID3D12Device* device=&deviceA; int value=10;
 Desc GetDesc(){return desc;}
 int GetDevice(Ptr<ID3D12Device>* d){d->p=device;return device?0:-1;}
};
struct ID3D12CommandQueue {};
struct Command {int Close(){return 0;}void CopyResource(ID3D12Resource* a, ID3D12Resource* b){a->value=b->value;}};
struct Fence {UINT64 completed=1;UINT64 GetCompletedValue(){return completed;}};
void Transition(Command*, ID3D12Resource*,unsigned,unsigned){}
struct GpuTime_Dx12 {explicit GpuTime_Dx12(ID3D12Device*){} void Start(Command*){} void End(Command*){}
 std::optional<float> ReadGpuTime(ID3D12CommandQueue*) {return {};}};
namespace Util {double MillisecondsNow(){return 1;} std::filesystem::path DllPath(){return "test.dll";}}
template<class T> struct Option{T v{};T value_or_default()const{return v;}};
struct Config {
 Option<bool> DlssNrEnabled,FGEnabled,LegacyFsrNative,FGXeFGLegacyNativeGuides; Option<float> AmdNrScale;
 bool IsFGEnabled()const{return FGEnabled.value_or_default();}
 static Config* Instance(){static Config c;return &c;}
};
enum class FGOutput{XeFG,DLSSG,Other}; enum class FGInput{Upscaler,Other};
enum class SwapchainInteropApi{Dx11wDx12,None};
enum class FGNvngxReplacement {None,Daniel,Custom};
struct State {
 void* currentFGSwapchain=nullptr;void* currentFeature=nullptr;void* currentFG=nullptr;
 bool fgChanged=false,isShuttingDown=false;
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
 std::string activeFgNvngxCustom;
 FGOutput activeFgOutput=FGOutput::XeFG;FGInput activeFgInput=FGInput::Upscaler;
 SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::Dx11wDx12;
 static State& Instance(){static State s;return s;}
};
namespace DlssNr {
 namespace Backend {inline bool supported=true;bool PresentRuntimeSupported(){return supported;}
  bool PresentWorkRequested(){return Config::Instance()->DlssNrEnabled.value_or_default();}}
 namespace AmdBridge {struct Settings{unsigned spinDraw=0;bool rawGuidesForActivation=false;};Settings SettingsFromConfig(const Config&,float){return {};}}
}
namespace NC=Lemmylevni::NrContinuity;
namespace FGHooks {inline bool external=false;bool IsDx12InteropPresentSC(void*){return external;}}
namespace MenuOverlayDx {void SpaceFrameGeneration(){}}
namespace Hudfix_Dx11 {void PresentEnd(){throw std::runtime_error("unexpected HUD boundary in FSR fixture");}}
namespace Drop=Lemmylevni::Telemetry::FrameDrop;
struct DXGI_SWAP_CHAIN_DESC {struct {UINT Width=1920,Height=1080;} BufferDesc;};
struct Swapchain {void GetDesc(DXGI_SWAP_CHAIN_DESC* d){*d={};}};
namespace Dx12SceneDepth {struct GuideLease;}
// Export is a controlled GPU boundary; the lease itself is the production class.
inline std::atomic_bool fixtureGuideLease{false};
namespace FG_Flags {constexpr unsigned DisplayResolutionMVs=1,InvertedDepth=2;}
struct FG_Constants{unsigned flags=0,displayWidth=0,displayHeight=0;};
enum class FG_ResourceValidity{UntilPresent};enum class FG_ResourceType{Velocity,Depth};
struct Dx12Resource{UINT width=0,height=0;unsigned state=0;FG_ResourceValidity validity{};FG_ResourceType type{};ID3D12Resource* resource=nullptr;};
struct FG {
 bool active=false,paused=false;int starts=0,evaluations=0,tags=0,tagsUnderLease=0;ID3D12CommandQueue q;
 StreamlineInputGeneration streamlineInputGeneration;
 std::shared_ptr<fg::FinalImageHistory> history=std::make_shared<fg::FinalImageHistory>();
 fg::FinalImageHistory& FinalImageHistory(){return *history;}
 UINT64 FrameCount(){return starts;}int GetIndex(){return starts%fg::FinalImageHistory::SlotCount;}
 virtual ~FG()=default;ID3D12CommandQueue* GetCommandQueue(){return &q;}
 UINT64 StartNewFrame(){return ++starts;}void SetFrameTimeDelta(double){}
 bool IsActive(){return active;}void Deactivate(){active=false;}bool IsPaused(){return paused;}
 bool FrameGenerationContext(){return true;}void EvaluateState(ID3D12Device*,FG_Constants){++evaluations;active=Config::Instance()->FGEnabled.v;}
 void SetCameraValues(float,float,float,float){} void SetMVScale(float,float){}void SetJitter(float,float){}
 void SetReset(int){}void SetInterpolationRect(UINT,UINT){}bool SetResource(Dx12Resource*){++tags;tagsUnderLease+=fixtureGuideLease.load();return true;}
};
struct XeFG_Dx12:FG {
 OwnedMutex Mutex;unsigned skipped=0;bool RecoverableAdmission(){return false;}void SkipPresentAdmission(){++skipped;}
 Swapchain* readerChain=nullptr;ID3D12CommandQueue *readerQueue=nullptr,*changedReaderQueue=nullptr;
 unsigned readerQueries=0;bool readerChanges=false;
 // SDK queue discovery is a boundary double. A second result can model a provider
 // changing its reader during EvaluateState; the production caller must recheck it.
 ID3D12CommandQueue* GuideReadQueue(Swapchain* chain){
  ++readerQueries;
  if(chain!=readerChain)return nullptr;
  return readerChanges && readerQueries>1 ? changedReaderQueue : readerQueue;
 }
};
struct DLSSG_Dx12:FG {void PauseForMissingHostGuides(){paused=true;}};
// Ordinary DX11 is the default; explicit caller-gate cases also select BridgeHost.
struct Dx11DepthCrossing {inline static bool host=false;static bool BridgeHost(){return host;}};
namespace AmdPresentExperimental {
 struct NativeMotionPair;
 inline bool target=true;bool IsTarget(){return target;}std::string Status(){return {};}
 LegacyGuideSafety::Snapshot GuideSafetyStatus(){return {};}
 namespace LegacyFsr {
 struct UpscaleSource {ID3D12Resource* canvas=nullptr;UINT renderWidth=0,renderHeight=0;bool nrFirst=false;};
 inline UpscaleSource PendingSource{};inline std::atomic<float> PublishedGpuMs{0};
 struct Inputs {
 Command* cmd=nullptr;ID3D12Device* device=nullptr;ID3D12CommandQueue* queue=nullptr;Fence* fence=nullptr;
 ID3D12Resource *colour=nullptr,*depth=nullptr,*motion=nullptr;
 unsigned format=1,width=0,height=0,renderWidth=0,renderHeight=0;
 bool requested=false,legacyOrigin=false,layers=false,realDepth=false,flowValid=false,depthReversed=false,cut=false;
 UINT64 stream=0,generation=0;double nowMs=0;
 };
 enum class Phase{Off,Failed,NotLegacy,Layers,NoRealDepth,NoMotion,Format};
 struct Stage {
 bool failedLatched=false,discard=false,runtime=false,failSdk=false,openFailed=false,guideFailed=false,resetOnNextRecord=false;int records=0,dispatches=0;
 unsigned frameId=0; Phase phase=Phase::Off;
 void Finish(bool){discard=false;}void Retire(){runtime=false;}void TryCloseRetired(){}bool Publish(Phase p){phase=p;return false;}
 bool Record(const Inputs& in){
  ++records;
// @STAGE@
  // D3D12/AMD SDK boundary double. Only production admission above is tested here.
  ++dispatches;
  if(failSdk){failedLatched=discard=true;return false;}
  runtime=true;in.colour->value=99;return true;
 }
 bool DiscardList(){return discard;}bool RescaleGuides(const Inputs&){return true;}std::string TakeLog(){return {};}
 };
 }
 struct Guides {Lemmylevni::Telemetry::GuideStage stage=Lemmylevni::Telemetry::GuideStage::Ready;
 bool preparedMotion=true,preparedDepth=true;DlssNr::LegacyFrame::SourceStamp attemptedSource{7,9};
 Ptr<ID3D12Resource> motion,depth,resetOnlyMotion,resetOnlyDepth;UINT width=1920,height=1080,outputWidth=0,outputHeight=0;
  bool lowConfidence=false,reset=false,bridgeReset=true,depthReversed=false;
  bool f5QualityResume=false,f5LocalConfidence=false;
  // @GUIDE_RESET@
  Lemmylevni::FrameProvenance::Token provenance;LegacyGuideSafety::FrameStamp submittedFrame{};
  FrameLifecycle::MotionEstimate estimate{};};
 struct ContextFixture {
 ID3D12Resource backResource,inputResource,motionResource,depthResource;
 Command command;ID3D12CommandQueue ownQueue;Fence ownedFence,ownedPostFence;
 Ptr<ID3D12Device> device{&deviceA};Ptr<Command> cmd{&command};Ptr<Fence> fence{&ownedFence};
 Ptr<ID3D12CommandQueue> queue{&ownQueue};
 Ptr<ID3D12Resource> input{&inputResource},motion{&motionResource},depth{&depthResource};
 UINT width=1920,height=1080,format=1;UINT64 serial=1,postSerial=0;
 ULONGLONG nrOnlyBusySince=0;
 Ptr<Fence> postFence;bool frameSubmissionUnconfirmed=false,postSubmissionUnconfirmed=false;
 bool stopped=false,previousReady=true,flow=true,lastDepthReal=false,legacyFsrApplied=false;
 bool mochizuki=true;int nrRecords=0,submissions=0,renderCalls=0;bool lastNeural=true,lastNativeGuides=false;
 UINT64 guideSampleSerial=0;ID3D12CommandQueue* seenReaderQueue=nullptr;
 LegacyFsr::Stage legacyFsr;std::unique_ptr<GpuTime_Dx12> legacyFsrTimer;
 NC::Observation observation;std::string status;
 struct {bool estimatedFlow=true,capturedDepth=true;} fsrObservation;
 bool Resume(){return false;}bool WaitForFrame(int){return previousReady;}void TimedOut(const char*){stopped=true;}
 void InvalidateResidualHistory(){} void InvalidateNeuralHistory(){}
 struct NrFrame{bool reset=false;};
 bool nrResetCarry=false; // 1.1.6 F2
 bool nrFirstFramePending=false;
 DlssNr::Backend::Live::Owner nrOwner;
 LmvEvidence::Correlation nrRequestKey{};
 static constexpr std::uint64_t requestGeneration=1;
 // This fixture supplies an already-prepared NR owner. The production selector
 // and failure/drain transitions are covered by the live-owner adapter fixture.
 bool UpdateNr(const NrFrame&,const DlssNr::AmdBridge::Settings&,DlssNr::LegacyFrame::SourceStamp stamp,
               const std::filesystem::path&, bool* preparingMochizuki=nullptr){
  if(preparingMochizuki)*preparingMochizuki=false;
  nrOwner.Follow({stamp.identity,stamp.generation});
  nrRequestKey=LmvEvidence::Request(LmvEvidence::Source(LmvEvidence::Current(),stamp.identity,stamp.generation),requestGeneration);
  return true;
 }
 struct Lease {void DiscardUnsubmitted(){}} *lease=nullptr;std::string observationDetail;
 bool Frame(ID3D12Resource* realDepth,bool neural){
  ++renderCalls;lastNeural=neural;
// @STOPPED@
  namespace Pacing=Lemmylevni::FramePacing;const int waitBudget=0;auto frameGrant=[&]{return Pacing::WaitBudget(waitBudget);};
  const bool capNrOnly=false;const int classifyBudget=waitBudget;
// @WAIT@
  const auto upscaleSource=LegacyFsr::PendingSource;
  const bool upscaleLayout=upscaleSource.canvas && !upscaleSource.nrFirst;
  UINT renderWidth=upscaleLayout?upscaleSource.renderWidth:0,renderHeight=upscaleLayout?upscaleSource.renderHeight:0;
// @DEPTH@
  lastDepthReal=realDepth!=nullptr;
  bool flowValid=flow;const bool depthReversed=false,useLayers=false;
  ID3D12Resource* back=&backResource;ID3D12Resource* nrInput=back;
  constexpr unsigned backState=0,nrInputState=0;
  DlssNr::LegacyFrame::SourceStamp source{1,1};
  NrFrame f;DlssNr::AmdBridge::Settings settings;std::filesystem::path directory;
  struct Model {void InvalidateHistory(){}} model;
  // Existing backend pointer is present to catch accidental NR execution while disabled.
  Model* mochizuki=this->mochizuki?&model:nullptr;
  Model* daniel=nullptr;[[maybe_unused]] bool danielQueueMatches=false;
// @NEURAL_INIT@
// @FSR@
// @NEURAL@
  const auto correlation=LmvEvidence::Current();
  constexpr auto expected=LmvEvidence::Correlation::SourceIdentity | LmvEvidence::Correlation::SourceGeneration |
                          LmvEvidence::Correlation::RequestGeneration | LmvEvidence::Correlation::OwnerEpoch;
  if((correlation.valid&expected)!=expected || correlation.sourceIdentity!=source.identity || correlation.sourceGeneration!=source.generation ||
     correlation.requestGeneration!=requestGeneration || correlation.ownerEpoch!=nrOwner.Epoch())
   throw std::runtime_error("selected frame lost source/request/owner correlation");
  nrRecords+=record;
  bool modified=false;
// @COPY@
  ++submissions;return flowValid;
 }
 };
 inline ContextFixture context;
 struct LayerInput {};
 bool Render(Swapchain*, ID3D12CommandQueue*, const std::filesystem::path&,
  DlssNr::AmdBridge::Settings,Guides* guides,bool neural,bool,DlssNr::LegacyFrame::FrameUse,ID3D12Resource* realDepth,
  const LayerInput* layer=nullptr,bool preferNativeGuides=false,Dx12SceneDepth::GuideLease* sourceLease=nullptr,
  FrameLifecycle::FrameIdentity callerFrame={},const NativeMotionPair* nativePair=nullptr,
  ID3D12CommandQueue* fgReadQueue=nullptr,GuideReadLease* fgLease=nullptr,bool dx9HostFg=false){
  if(dx9HostFg!=Dx11DepthCrossing::host)throw std::runtime_error("caller dropped the bridge-host telemetry route");
  if(layer)throw std::runtime_error("unexpected layer in FSR caller fixture");
  if(sourceLease || callerFrame!=FrameLifecycle::FrameIdentity{} || nativePair)
   throw std::runtime_error("unexpected depth lease/native motion input in FSR caller fixture");
  if(!fgLease || fgLease->Held())throw std::runtime_error("caller must supply its empty guide lease");
  context.lastNativeGuides=preferNativeGuides;
  context.seenReaderQueue=fgReadQueue;
  *guides={};
  try {if(!context.Frame(realDepth,neural))return false;
   guides->estimate.confidence.sampleSerial=context.guideSampleSerial;
   if(context.guideSampleSerial && fgReadQueue)fgLease->Acquire(fixtureGuideLease);
   guides->motion=context.motion;guides->depth=context.depth;return true;
  }catch(const std::exception&){context.stopped=true;return false;}
 }
}
struct Upscale {ID3D12Resource* canvas=nullptr;UINT w=960,h=540;bool nrFirst=false;
 ID3D12Resource* Canvas(){return canvas;}UINT RenderWidth(){return w;}UINT RenderHeight(){return h;}bool NrFirst(){return nrFirst;}};
struct Crossing{int used=0;void Used(ID3D12CommandQueue*){++used;}};
struct Presenter {
 Swapchain swap;FG* _fg=nullptr;Swapchain* _fgSwapChain=&swap;ID3D12Device* _dx12Device=&deviceA;
 bool _upscaleActive=false;Upscale* _upscale=nullptr;Crossing _depthCrossing;double _presentReturnedMs=0;
 unsigned _guideMisses=0;UINT64 _lastGuideWarningMs=0;
 struct {void Usable(){} bool Admit(UINT64){return false;}} _guideGap; // 1.1.7.3 short-gap hold: tested by test_guide_gap1173
 std::atomic<std::uint32_t> _anrFirstUseStages{0};
 Lemmylevni::Telemetry::FrameDrop::Frame trace;
 bool Present(ID3D12Resource* realDepth){
  const bool traceEnabled=true;const UINT64 traceStartNs=0;trace={};
  // These FSR cases do not enter native XeFG's busy-owner/HUD handoff.
  // Fail if the production flow unexpectedly reaches that external boundary.
  const bool dx11HudfixPresent=false;
  const auto finishTrace=[](int,Lemmylevni::Telemetry::FrameDrop::Failure)->bool{
   throw std::runtime_error("unexpected native XeFG busy-owner handoff in FSR fixture");};
// @CALLER@
  return attemptedOwnedRender;
 }
};
int failures=0,checks=0;
void expect(bool okay,const std::string& name){++checks;std::printf("%s %s\n",okay?"PASS":"FAIL",name.c_str());failures+=!okay;}
template<class T>void reset(Presenter& p,T& fg){
 if(fixtureGuideLease.load())throw std::runtime_error("prior Present retained a CPU guide lease");
 *Config::Instance()={};State::Instance()={};DlssNr::Backend::supported=true;
 AmdPresentExperimental::target=true;FGHooks::external=false;Dx11DepthCrossing::host=false;
 AmdPresentExperimental::context=AmdPresentExperimental::ContextFixture{};
 // Restore self-pointers after moving the fixture into its stable address.
 auto& c=AmdPresentExperimental::context;c.input=&c.inputResource;c.motion=&c.motionResource;c.depth=&c.depthResource;
 c.cmd=&c.command;c.fence=&c.ownedFence;c.queue=&c.ownQueue;
 std::destroy_at(&fg);std::construct_at(&fg);p._fg=&fg;p._upscaleActive=false;p._upscale=nullptr;
 p._anrFirstUseStages=0;
 State::Instance().currentFGSwapchain=p._fgSwapChain;AmdPresentExperimental::LegacyFsr::PendingSource={};
 State::Instance().currentFG=&fg;
}
int main(){
 Presenter p;FG fg;ID3D12Resource realDepth;
 struct Row{bool nr,fg,fsr,render,neural,dispatch;};
 const Row rows[]={{0,0,0,0,0,0},{0,0,1,1,0,1},{0,1,0,1,0,0},{0,1,1,1,0,1},
                   {1,0,0,1,1,0},{1,0,1,1,1,1},{1,1,0,1,1,0},{1,1,1,1,1,1}};
 for(const auto& row:rows){reset(p,fg);auto& cfg=*Config::Instance();auto& c=AmdPresentExperimental::context;
  cfg.DlssNrEnabled.v=row.nr;cfg.FGEnabled.v=row.fg;cfg.LegacyFsrNative.v=row.fsr;
  const bool entered=p.Present(&realDepth);
  const auto name=std::string("matrix nr=")+char('0'+row.nr)+" fg="+char('0'+row.fg)+" fsr="+char('0'+row.fsr);
  expect(entered==row.render && c.nrRecords==row.neural && c.legacyFsr.dispatches==row.dispatch,name+" admission/model/FSR");
  expect(fg.starts==row.fg && fg.active==row.fg && fg.tags==(row.fg?2:0),name+" FG remains independent");
  expect(c.backResource.value==(row.dispatch?99:10),name+" current FSR output reaches frame");
  expect(p.trace.realDepth==row.render && p.trace.guideValid==row.render,name+" actual caller trace remains active");
 }
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;DlssNr::Backend::supported=false;
 expect(p.Present(&realDepth) && AmdPresentExperimental::context.legacyFsr.dispatches==1,"FSR does not depend on NR backend selection");
 for(int kind=0;kind<9;++kind){reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;auto& c=AmdPresentExperimental::context;
  ID3D12Resource bad=realDepth;ID3D12Resource* candidate=&bad;
  switch(kind){case 0:candidate=nullptr;break;case 1:bad.desc.Width=1;break;case 2:bad.desc.Height=1;break;
   case 3:bad.desc.Format=1;break;case 4:bad.desc.SampleDesc.Count=2;break;case 5:bad.desc.MipLevels=2;break;
   case 6:bad.device=&deviceB;break;case 7:candidate=c.depth.Get();break;case 8:bad.desc.DepthOrArraySize=2;break;}
  p.Present(candidate);expect(c.renderCalls==1 && c.legacyFsr.dispatches==0 && c.backResource.value==10 && c.nrRecords==0 && !fg.active,"invalid depth fallback "+std::to_string(kind));
 }
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;AmdPresentExperimental::context.flow=false;p.Present(&realDepth);
 expect(AmdPresentExperimental::context.legacyFsr.dispatches==0 && AmdPresentExperimental::context.backResource.value==10,"motion warming preserves original frame");
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;auto& c=AmdPresentExperimental::context;c.legacyFsr.failSdk=true;p.Present(&realDepth);
 expect(!c.stopped && c.legacyFsr.dispatches==1 && c.submissions==0 && c.backResource.value==10,"partial SDK failure discards frame recording");
 p.Present(&realDepth);expect(c.legacyFsr.dispatches==1 && c.submissions==1 && !c.stopped,"clean fallback submits after a discarded partial recording");
 for(int kind=0;kind<3;++kind){reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;c.previousReady=false;
  if(kind==1)c.frameSubmissionUnconfirmed=true;
  if(kind==2)c.ownedFence.completed=UINT64(-1);
  p.Present(&realDepth);expect(c.legacyFsr.dispatches==0 && c.submissions==0 && c.backResource.value==10,"prior queue/resource fence rejects reuse "+std::to_string(kind));
 }
 for(int kind=0;kind<3;++kind){reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;c.previousReady=false;
  c.postFence=&c.ownedPostFence;c.postSerial=2;c.ownedPostFence.completed=1;
  if(kind==1)c.postSubmissionUnconfirmed=true;
  if(kind==2)c.ownedPostFence.completed=UINT64(-1);
  p.Present(&realDepth);
  const auto wanted=kind==0?Lemmylevni::FramePacing::State::Busy:Lemmylevni::FramePacing::State::Unsafe;
  expect(c.legacyFsr.dispatches==0 && c.submissions==0 && c.backResource.value==10 &&
         Lemmylevni::FramePacing::Published.Read().state==wanted,
         "post proof controls admission despite completed main fence "+std::to_string(kind));
 }
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;c.postFence=&c.ownedPostFence;c.postSerial=1;
 p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==1 && c.submissions==1 && c.backResource.value==99,
        "completed main and post proof admits FSR-only frame");
 for(int kind=0;kind<4;++kind){reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;
  Config::Instance()->FGXeFGLegacyNativeGuides.v=kind!=3;Dx11DepthCrossing::host=kind!=0;
  if(kind==2)State::Instance().activeFgOutput=FGOutput::DLSSG;
  p.Present(&realDepth);
  expect(c.lastNativeGuides==(kind==1) && !c.lastNeural && c.legacyFsr.dispatches==1,
         "native guide request forwards only enabled XeFG BridgeHost "+std::to_string(kind));
 }
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;fg.active=true;p.Present(&realDepth);
 expect(!fg.active && fg.starts==0 && fg.tags==0,"FSR-only frame shuts down previously enabled FG");
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;p.Present(&realDepth);
 Config::Instance()->LegacyFsrNative.v=false;c.backResource.value=20;p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==1 && c.backResource.value==20 && c.nrRecords==0,"ordinary off toggle preserves new original frame");
 Config::Instance()->LegacyFsrNative.v=true;p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==2 && c.backResource.value==99 && c.nrRecords==0 && !fg.active,"ordinary on toggle resumes FSR without NR or FG");
 for(int kind=0;kind<6;++kind){reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;
  switch(kind){case 0:State::Instance().currentFGSwapchain=nullptr;break;case 1:FGHooks::external=true;break;
   case 2:State::Instance().currentFeature=&p;break;case 3:AmdPresentExperimental::target=false;break;
   case 4:State::Instance().activeFgOutput=FGOutput::Other;break;case 5:p._fg=nullptr;break;}
  expect(!p.Present(&realDepth) && c.legacyFsr.dispatches==0,"foreign/unavailable presenter admission preserved "+std::to_string(kind));
 }
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;State::Instance().activeFgInput=FGInput::Other;p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==1 && fg.evaluations==0 && fg.starts==0,"FSR independent of FG input selection");
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;State::Instance().activeFgOutput=FGOutput::DLSSG;p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==1 && fg.starts==0,"DLSSG presenter supports independent FSR");
 reset(p,fg);Config::Instance()->LegacyFsrNative.v=true;ID3D12Resource canvas;Upscale up;up.canvas=&canvas;p._upscale=&up;p._upscaleActive=true;
 realDepth.desc.Width=960;realDepth.desc.Height=540;p.Present(&realDepth);
 expect(c.legacyFsr.dispatches==1 && !AmdPresentExperimental::LegacyFsr::PendingSource.canvas && c.backResource.value==99,"upscale source used and cleared after FSR-only frame");
 // A delayed sample may be tagged only with the same proven reader returned at
 // preparation. Current guides retain their existing no-delayed-proof path.
 // Literal expectations catch bypassing readerMatches and releasing the lease
 // before the actual caller's SDK resource-tag boundaries.
 struct ReaderRow{bool sampled,queue,change;int tags;};
 const ReaderRow readers[]={{true,true,false,2},{true,false,false,0},{true,true,true,0},{false,false,false,2}};
 realDepth.desc.Width=1920;realDepth.desc.Height=1080;
 for(unsigned i=0;i<4;++i){
  XeFG_Dx12 xe;reset(p,xe);ID3D12CommandQueue originalReader,changedReader;
  const auto& row=readers[i];Config::Instance()->LegacyFsrNative.v=true;Config::Instance()->FGEnabled.v=true;
  xe.readerChain=p._fgSwapChain;xe.readerQueue=row.queue?&originalReader:nullptr;
  xe.readerChanges=row.change;xe.changedReaderQueue=&changedReader;
  c.guideSampleSerial=row.sampled?12:0;
  const bool entered=p.Present(&realDepth);
  expect(entered && c.legacyFsr.dispatches==1 && xe.tags==row.tags &&
         c.seenReaderQueue==(row.queue?&originalReader:nullptr) &&
         xe.tagsUnderLease==((row.sampled && row.queue && !row.change)?2:0),
         "caller sampled-guide reader proof and tag lease "+std::to_string(i));
  expect(!fixtureGuideLease.load(),"caller releases guide lease after Present "+std::to_string(i));
 }
 std::printf("checks=%d failures=%d; CPU boundary fixtures; GPU not executed\n",checks,failures);return failures?1:0;
}
'''


class FsrAdmission1472Test(unittest.TestCase):
    def test_production_admission_depth_fallback_and_lifecycle(self):
        sections = production()
        unit = FIXTURE
        for name, source in sections.items():
            unit = unit.replace('// @' + name + '@', source)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(os.environ.get('FSR_ADMISSION_1472_OUT', temp))
            out.mkdir(parents=True, exist_ok=True)
            cpp, binary = out / 'fsr-admission.cpp', out / 'fsr-admission'
            cpp.write_text(unit)
            command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-pthread', '-I'+str(ROOT/'OptiScaler'),
                       '-fsanitize=undefined', '-fno-sanitize-recover=all', str(cpp), '-o', str(binary)]
            build = subprocess.run(command, capture_output=True, text=True)
            (out / 'compile.log').write_text(build.stdout + build.stderr)
            self.assertEqual(build.returncode, 0, 'HARNESS COMPILE ERROR:\n' + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            (out / 'run.log').write_text(run.stdout + run.stderr)
            (out / 'results.json').write_text(json.dumps({
                'passed': run.returncode == 0, 'compile_command': command,
                'compile_exit_code': build.returncode, 'run_exit_code': run.returncode,
                'production_sections_sha256': {name: hashlib.sha256(s.encode()).hexdigest() for name, s in sections.items()},
                'gpu_executed': False, 'windows_executed': False, 'amd_dll_executed': False,
                'scope': 'Unmodified extracted production caller, depth-validation, FSR, NR admission, copy and queue-admission control flow.',
                'boundary_doubles': ['D3D resources/queues', 'AMD SDK dispatch result', 'NR model call', 'FG backend/reader queue lookup', 'guide export result', 'OS last-error/thread', 'logger'],
            }, indent=2) + '\n')
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main()
