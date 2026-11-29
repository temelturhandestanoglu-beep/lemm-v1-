#include "OptiScaler/diagnostics/FaultEvidenceOperations.h"
#include "runtime-driver.inc"
#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"
#include "OptiScaler/dlssnr/amd/PresentContinuity.h"
#include "OptiScaler/dlssnr/amd/PreSrSubmissionState.h"
#include "OptiScaler/dlssnr/backend/NrLiveSwitch.h"
#include <algorithm>
#include <array>
#include <memory>
#include <thread>
#include <future>
#include <chrono>
#include <cmath>
#include "OptiScaler/diagnostics/NrFrameDiagnostics.h"
namespace NrDiag=Lemmylevni::NrDiagnostics;
void Check(int result){if(result<0)throw std::runtime_error("check failed");}
using UINT=unsigned;
using UINT64=uint64_t;
constexpr unsigned D3D12_RESOURCE_DIMENSION_TEXTURE2D=2;
constexpr unsigned D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL=2;
enum DXGI_FORMAT {DXGI_FORMAT_UNKNOWN,DXGI_FORMAT_R32_TYPELESS,DXGI_FORMAT_D32_FLOAT,DXGI_FORMAT_R32_FLOAT,
 DXGI_FORMAT_R32G8X24_TYPELESS,DXGI_FORMAT_D32_FLOAT_S8X24_UINT,DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS,
 DXGI_FORMAT_R16_TYPELESS,DXGI_FORMAT_D16_UNORM,DXGI_FORMAT_R16_UNORM};
struct RuntimeDepthBoundary {
#include "runtime-depth-format.inc"
};
struct ID3D12Resource {double pixel=10,alpha=.75;struct Desc{unsigned Width=32,Height=32,Dimension=2,DepthOrArraySize=1,Flags=0;DXGI_FORMAT Format=DXGI_FORMAT_R32_FLOAT;struct{unsigned Count=1;}SampleDesc;};Desc GetDesc(){return {};}};
struct ID3D12CommandList {unsigned id=0;std::function<void()> execute;
 ID3D12CommandList(unsigned value=0):id(value){}virtual ~ID3D12CommandList()=default;
 virtual int QueryInterface(int,void** out){*out=nullptr;return -1;}
};
struct Command : ID3D12CommandList {
 bool failClose=false;std::vector<std::function<void()>> actions;
 int Close(){return failClose?-1:0;}
 void Run(){for(auto& a:actions)a();}
};
struct IUnknown {void Release(){}};
struct FakeFence {uint64_t completed=0,signaled=0;uint64_t GetCompletedValue(){return completed;}};
constexpr unsigned D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_COMMAND_LIST_TYPE_COMPUTE=2;
#define IID_PPV_ARGS(pp) 0,reinterpret_cast<void**>(pp)
#define SUCCEEDED(x) ((x)>=0)
template<class T>struct TestPtr {T* pointer=nullptr;T* Get()const{return pointer;}T* operator->()const{return pointer;}T** operator&(){return &pointer;}explicit operator bool()const{return pointer!=nullptr;}};
constexpr int IID_IUnknown=0;
struct ID3D12CommandQueue: IUnknown {
 std::vector<unsigned> executions,batches;bool failSignal=false,throwSignal=false;unsigned type=D3D12_COMMAND_LIST_TYPE_DIRECT;IUnknown* alias=nullptr;
 struct Desc{unsigned Type;};Desc GetDesc(){return {type};}
 int QueryInterface(int,void** p){*p=alias?alias:this;return 0;}
 int Signal(FakeFence* f,uint64_t value){if(throwSignal)throw std::runtime_error("signal exception");if(failSignal)return -1;f->signaled=value;return 0;}
};
#define WINAPI
#include "OptiScaler/dlssnr/submission/SubmissionTls.h"
namespace Cut {
#include "cut.inc"
}
namespace LmxxfCut=Cut;
namespace DlssNr::Submission {
inline void Raw(ID3D12CommandQueue* q,unsigned count,ID3D12CommandList* const* c){q->batches.push_back(count);for(unsigned i=0;i<count;++i){q->executions.push_back(c[i]->id);if(c[i]->execute)c[i]->execute();}}
}
#define FAILED(x) ((x)<0)
constexpr int LMXXF_NR_OK=0;
struct Api {
 struct {std::function<int(void*,void*,ID3D12CommandQueue*)> EnqueueHip;
 std::function<int(void*,void*)> CancelUnsubmitted;} table;
 std::function<unsigned()> getFeatures;std::function<int(void*,MochizukiNrInfo*)> getInfo;
};
class LmxxfBackend {
public:
 struct GuideBoundary{template<class...T>void Submitting(T...){}template<class...T>void Submitted(T...){}};GuideBoundary* guides=nullptr;
 void TrackIdleQueue(ID3D12CommandQueue*){}
 Api* api=nullptr;void* session=this;
 struct {void* job;ID3D12CommandList* cmd;bool producerSubmitted=false;LmvEvidence::Correlation evidence{};}pendingJobInfo{this,nullptr};
 std::atomic<ID3D12CommandList*>pendingList{nullptr};std::mutex jobMutex;
 void InvalidateFastInfo(unsigned){}
 bool SubmitGameLists(ID3D12CommandList*,ID3D12CommandQueue*,ID3D12CommandList*,ID3D12CommandList*,bool,const std::function<bool(const MochizukiNrInfo*)>&);
};
#include "game-submit.inc"
using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1;
namespace DlssNr::AmdBridge {
#include "explicit-stage.inc"
}
struct Frame {ID3D12Resource* colour;ID3D12Resource* depth;ID3D12Resource* motion;unsigned width=32,height=32;bool reset=false;float jitterX=.25f,jitterY=.5f;bool afterUpscale=false;float motionScaleX=1,motionScaleY=1;unsigned motionWidth=32,motionHeight=32,guideWidth=32,guideHeight=32;D3D12_RESOURCE_STATES motionState=1,depthState=1;bool depthInverted=false;};
namespace AmdPreSr {using Frame=::Frame;}
struct PersonSettings{};
struct Effect {
 ID3D12Resource out;unsigned recorded=0;bool blended=false,fail=false;ID3D12Resource* firstSeen=nullptr;
 void Invalidate(){}void Idle(){}std::string DiagnosticReport(){return {};}
 ID3D12Resource* Change(Command* c,ID3D12Resource* in,double delta){++recorded;if(fail)throw std::runtime_error("effect fail");c->actions.push_back([=,this]{out=*in;out.pixel+=delta;});return &out;}
 ID3D12Resource* Record(Command* c,const Frame&,ID3D12Resource* first,ID3D12Resource* in,bool,bool continuous,int,PersonSettings){firstSeen=first;blended=continuous;return Change(c,in,first?3:0);}
 ID3D12Resource* Record(Command* c,const Frame&,ID3D12Resource* in,bool continuous,float,float){blended=continuous;return Change(c,in,continuous?100:2);}
 ID3D12Resource* Record(Command* c,ID3D12Resource* in,unsigned,unsigned,bool sdr){return sdr?Change(c,in,5):in;}
 ID3D12Resource* Unwarp(Command* c,const Frame&,ID3D12Resource* in,Command* =nullptr){return Change(c,in,4);}
 template<class...T>void Submitted(T...){}
};
struct LutAtomic {Effect effect;Effect* load(std::memory_order){return &effect;}};
struct Deferred {AmdPresentExperimental::FrameIdentity identity{1,1,2,3,8};ID3D12Resource* result;ID3D12Resource* first;};
struct Pool {ID3D12Resource stable;unsigned bits=0;
 template<class T>void Write(T&,ID3D12Resource* result,unsigned,unsigned){command->actions.push_back([=,this]{stable=*result;if(bits){const double max=double((1u<<bits)-1);stable.pixel=std::round(std::clamp(stable.pixel,0.,1.)*max)/max;}});}
 Command* command;
};
struct Bridge {
 ID3D12Resource source,motion,depth,network,first;
 Frame f{&source,&depth,&motion};Command game,inputs,outputs,tail,consumer;
 Pool owned;Pool* pool=&owned;Command* producer=&inputs;Command* effects=&tail;
 struct Slot {bool effectsRecorded=false;} storage;Slot* slot=&storage;
 Deferred data{{1,1,2,3,8},&network,&first};Deferred* deferred=&data;
 Effect personStorage,residualStorage,fov;Effect* person=&personStorage;Effect* stabilizer=&residualStorage;Effect* foveationPass=&fov;
 LutAtomic postLut;
 bool applyModel=true,foveated=false,personWanted=true,personReady=true,jitteredMotion=false,stabilizerFailed=false,sourceSdr=true;
 bool nrFirstFramePending=false;
 unsigned personPasses=3;float strength=1,threshold=1;int mask=0;PersonSettings personSettings;
 uint64_t preSrHistorySerial=9;
 uint64_t stageHistoryGap=0,stageHistoryAcceptedGap=0,stageGap=0;bool stageGapReset=false;
 uint64_t epoch=1,preSrEpoch=1,serial=10,runSerial=10,inputAt=100;
 AmdPresentExperimental::ResidualContinuity preSrHistory{{1,1,2,3,7},99,2};
 ID3D12Resource* preSrHistorySource=&source;ID3D12Resource* preSrHistoryDepth=&depth;
 ID3D12CommandQueue queue;ID3D12CommandQueue* actualQueue=&queue;
 double seen=-1;
 Bridge(){
  owned.command=effects;network.pixel=99;first.pixel=11;
  game.id=1;inputs.id=2;outputs.id=3;tail.id=4;consumer.id=5;
  // The SR address is recorded before the runtime is enqueued, and never changed.
  auto* fixed=&owned.stable;
  game.execute=[&]{owned.stable=source;};
  consumer.execute=[&,fixed]{seen=(applyModel?fixed:&source)->pixel;};
  inputs.execute=[&]{network=source;};outputs.execute=[&]{network.pixel+=7;};tail.execute=[&]{tail.Run();};
 }
 void BindReset() {
  constexpr int NVSDK_NGX_Parameter_Reset=1,NVSDK_NGX_Result_Success=0;
  struct Params {int Get(int,unsigned* reset){*reset=0;return 0;}} storage;auto* params=&storage;unsigned reset=0;
#include "reset.inc"
  this->stageGap=stageGap;this->stageGapReset=stageGapReset;
 }
 NrDiag::Event submitted,event;
 bool Finish(const MochizukiNrInfo* proof) {
#include "game-consumer.inc"
 }
};
struct NativePool {
 template<class T>using Ptr=TestPtr<T>;
 struct Slot {
  AmdPreSr::PreSrSubmission::State state;ID3D12CommandList* game=nullptr;
  DlssNr::AmdBridge::ExplicitStage stage{};
  FakeFence storage;Ptr<FakeFence> fence{&storage};Ptr<IUnknown> queueIdentity;
  bool inFlight=false,submitted=false,parked=false,runtimeRecorded=false;uint64_t value=0;
  std::uint64_t admittedModelEpoch=0;
  unsigned long long submittingSeen=0,submittedSeen=0,recycledSeen=0;
  Slot(){state.lifetime.Record(1);state.lifetime.Seal(1);}
 };
 std::array<std::unique_ptr<Slot>,3> slots;std::vector<std::unique_ptr<Slot>> parked;std::mutex mutex;
 std::uint64_t submittedModelEpoch=0;
 struct{unsigned long long submittingCalls=0,submittingMatches=0,submittedMatches=0,signals=0,signalFailures=0,poisons=0,recycledCalls=0,recycledMatches=0;}events;
#include "pool-methods.inc"
#include "stage-duplicate.inc"
};
struct PersonProof {
 struct Capture {enum {Free,Recorded,Submitted} state=Recorded;ID3D12CommandList* list;};
 bool submissionProofOnly=false;std::mutex captureMutex;std::array<Capture,2> captures;
#include "person-proof.inc"
};
// The actual Run serial/duplicate branch controls the same Bridge whose complete
// production deferred consumer commits and tests history below. No copied serial policy.
bool StartStageInput(NativePool& owned,ID3D12CommandList* cmd,
                     const DlssNr::AmdBridge::ExplicitStage* stage,uint64_t& runSerial,uint64_t& stageHistoryGap) {
 std::atomic<NativePool*> preSrSubmissions{&owned};NrDiag::Event event;
#include "stage-serial.inc"
 return false;
}
void DuplicateHistoryCase(bool duplicate,bool foveated) {
 Bridge b;b.runSerial=9;b.foveated=foveated;b.personWanted=!foveated;
 NativePool pool;pool.slots[0]=std::make_unique<NativePool::Slot>();
 auto& reservation=*pool.slots[0];reservation.game=&b.game;
 DlssNr::AmdBridge::ExplicitStage stage{&b.source,&b.owned.stable,1,1,32,32};
 Expect(!StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"A records neural work");
 b.BindReset();b.serial=b.runSerial;const auto pendingSerial=b.serial;
 reservation.stage=stage; // production Reserve retains this exact contract
 std::function<void()> duplicateContinuation;
 if(duplicate) {
  // Record B's later write/copy; A's native between work executes before this
  // continuation. The stage fixture executes the actual copy/state helper.
  duplicateContinuation=[&]{b.source.pixel=60;b.owned.stable=b.source;};
  Expect(StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"rewritten B declines duplicate neural work");
 }
 // A is still pending when B is skipped. Its later actual accepted consumer
 // must be allowed to commit A without erasing evidence of the skipped B.
 Producer runtime;runtime.core.observed={14,true,2};runtime.job.controls.apply_model=true;
 Api api;MochizukiNrInfo proof{};unsigned enqueues=0;uint64_t modelFrame=8;
 api.getFeatures=[](){return 3u;};
 api.table.EnqueueHip=[&](void*,void*,ID3D12CommandQueue*){++enqueues;proof=runtime.Run();return 0;};
 api.getInfo=[&](void*,MochizukiNrInfo* out){*out=proof;out->model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;out->model_generation=2;out->model_settings_generation=3;out->fast_frame_id=modelFrame;return 0;};
 LmxxfBackend backend;backend.api=&api;backend.pendingJobInfo.cmd=&b.game;
 Expect(backend.SubmitGameLists(&b.game,&b.queue,&b.inputs,&b.outputs,true,[&](const auto* current){return b.Finish(current);}),"pending A actual model proof remains accepted after duplicate");
 Expect(b.preSrHistorySerial==pendingSerial&&b.preSrHistory.accepted.frame==8&&enqueues==1,"A commits after B was skipped without a second model submission");
 if(duplicateContinuation){duplicateContinuation();Expect(b.owned.stable.pixel==60&&enqueues==1,"B continuation retains current input and never submits a second model");}
 pool.Recycled(&b.game);
 Expect(!StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"Reset permits C neural recording");
 b.BindReset();b.serial=b.runSerial;Expect(b.serial==pendingSerial+(duplicate?2:1),"actual duplicate branch carries a real-input serial gap past pending commit and Reset");b.inputAt=101;b.data.identity.frame=++modelFrame;b.tail.actions.clear();
 const bool jitterHistory=true,haveFoveationJitter=true;const auto& f=b.f;
 const auto lastFoveationSerial=pendingSerial;const auto runSerial=b.runSerial;
 const int lastFoveationGrid=1,requestedGrid=1;const float lastFoveationJitterX=1,lastFoveationJitterY=2;
 struct{float jitterStepX=0,jitterStepY=0;}options;
#include "foveation-jitter.inc"
 Expect((options.jitterStepX!=0&&options.jitterStepY!=0)==!duplicate,"actual next foveation jitter gate sees duplicate real-input gap");
 backend.pendingJobInfo.cmd=&b.game;backend.pendingJobInfo.job=&backend;backend.pendingJobInfo.producerSubmitted=false;
 Expect(backend.SubmitGameLists(&b.game,&b.queue,&b.inputs,&b.outputs,true,[&](const auto* current){return b.Finish(current);}),"C remains admitted after the gap");
 Expect(b.residualStorage.blended==!duplicate,"accepted C cannot blend residual across skipped duplicate B");
 if(!foveated)Expect(b.personStorage.blended==!duplicate,"accepted C cannot blend person history across skipped duplicate B");
 Expect(enqueues==2,"A and C execute once each; duplicate B never submits neural work");
}
namespace LemmylevniControls{struct Options{int interleaved=0;};inline Options Read(){return {};}}
unsigned RuntimeReset(const Frame& frame,bool temporalEnabled=true,bool* motionForwarded=nullptr) {
 struct Flag{bool v=false;bool has_value(){return false;}bool value(){return v;}bool value_or_default(){return v;}};
 struct Scalar{float value_or_default(){return 0.f;}};
 struct Config{Flag MochizukiTemporal,LmxxfTemporal,MochizukiJitterHistory,LmxxfSmoothResidual;Scalar LmxxfSmoothThreshold,LmxxfSmoothStrength;static Config* Instance(){static Config config;return &config;}};
 Config::Instance()->LmxxfTemporal.v=temporalEnabled;
 auto Lmxxf=[](){return true;};bool haveJitter=false;float lastJitterX=0,lastJitterY=0;void* device=nullptr;Command* cmd=nullptr;std::mutex jobMutex;struct Game{Command* game;};Game* game=nullptr;bool ownLists=true;
 struct MochizukiGuides:RuntimeDepthBoundary{struct Out{ID3D12Resource* motion=nullptr;D3D12_RESOURCE_STATES motionState=1;ID3D12Resource* depth=nullptr;D3D12_RESOURCE_STATES depthState=1;};MochizukiGuides(void*){}Out Prepare(Command*,const Frame&,bool,float,float,Command*,bool){return {};}};
 struct {bool rawGuidesForActivation=false;} settings;
 std::unique_ptr<MochizukiGuides> guides;
 constexpr unsigned LMXXF_NR_FRAME_FLAG_TEMPORAL=1,LMXXF_NR_FRAME_FLAG_SMOOTH_RESIDUAL=2;
 struct{unsigned reset=0,flags=0,motion_state=0,motion_width=0,motion_height=0,depth_state=0,depth_inverted=0,color_width=32,color_height=32;ID3D12Resource* motion=nullptr,*depth=nullptr;float motion_scale_x=0,motion_scale_y=0,smooth_threshold=0,smooth_strength=0;}fi;
#define LOG_WARN(...) ((void)0)
#include "runtime-reset.inc"
#undef LOG_WARN
 if(motionForwarded)*motionForwarded=fi.motion!=nullptr;
 return fi.reset;
}
// This fixture is synchronous; observe without changing which reset the next production body consumes.
uint32_t PendingReasons(MochizukiCompletion::PendingReset& pending){const auto reasons=pending.Take();pending.Request(reasons);return reasons;}
bool RuntimePreparedReset(bool motionAvailable,unsigned reset,MochizukiCompletion::PendingReset& pending) {
 struct Runtime{bool reno=false;bool motion_without_depth(){return false;}} runtime;
 struct Session{MochizukiCompletion::PendingReset& resetPending;Runtime* runtime;} storage{pending,&runtime};auto* s=&storage;
 struct Info{unsigned motion_state=1,depth_state=1,depth_inverted=0;float motion_scale_x=1,motion_scale_y=1;unsigned reset;uint64_t frame_id=1;} input{{},{},{},1,1,reset};auto* info=&input;
 struct Job{enum{Uploaded,Padded,Rescaled};ID3D12Resource* motion=nullptr,*depth=nullptr;D3D12_RESOURCE_STATES motionState=1,depthState=1;unsigned motionWidth=0,motionHeight=0;float motionScaleX=0,motionScaleY=0;bool depthInverted=false,reset=false;uint32_t resetReasons=0;struct{bool enabled=true;}controls;int motionPath=Uploaded;}next;
 struct{bool vk;}mf{motionAvailable};struct{bool bucketed=false;unsigned width=32,height=32,motionWidth=32,motionHeight=32;}g;
 ID3D12Resource motionResource;auto* motion=&motionResource;ID3D12Resource* depth=nullptr;
 unsigned motionW=32,motionH=32,w=32,h=32;const bool ilDepth=false;const uint64_t previousFrameId=0,previousFrameTick=100,now=100;
#include "runtime-pending-reset.inc"
 return next.reset;
}
void RuntimeDeferredResetCase(bool missingMotion) {
 ID3D12Resource source,depth,motion;Frame frame{&source,&depth,&motion};frame.reset=true;
 if(missingMotion)frame.motion=nullptr;
 MochizukiCompletion::PendingReset pending{0};bool forwarded=true;
 const auto first=RuntimeReset(frame,missingMotion,&forwarded);
 Expect(!forwarded&&first==1,"reset-bearing non-temporal/no-motion API frame still preserves reset field");
 Expect(!RuntimePreparedReset(forwarded,first,pending)&&PendingReasons(pending),"actual runtime no-motion branch retains pending reset without using temporal history");
 frame.motion=&motion;frame.reset=false;
 const auto next=RuntimeReset(frame,true,&forwarded);
 Expect(forwarded&&next==0,"next normal temporal frame need not repeat bridge reset");
 Expect(RuntimePreparedReset(forwarded,next,pending)&&!PendingReasons(pending),"actual later temporal job consumes retained runtime reset");
 Expect(!RuntimePreparedReset(forwarded,next,pending),"consecutive no-gap temporal job is not reset again");
}
void RuntimeGapCase(bool newerDuplicate,int failedNext,bool nonTemporalReset=false) {
 Bridge b;b.runSerial=9;
 NativePool pool;pool.slots[0]=std::make_unique<NativePool::Slot>();auto& reservation=*pool.slots[0];reservation.game=&b.game;
 DlssNr::AmdBridge::ExplicitStage stage{&b.source,&b.owned.stable,1,1,32,32};
 auto record=[&] {
  Expect(!StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"new recording is eligible");
  b.BindReset();b.serial=b.runSerial;
  reservation.state={};reservation.state.lifetime.Record(1);reservation.state.lifetime.Seal(1);reservation.stage=stage;
 };
 Producer runtime;runtime.core.observed={14,true,2};runtime.job.controls.apply_model=true;
 Api api;MochizukiNrInfo proof{};uint64_t modelFrame=8;int failure=0;
 MochizukiCompletion::PendingReset runtimePending{0};bool temporalEnabled=true,lastRuntimeReset=false;
 api.getFeatures=[](){return 3u;};
 api.table.EnqueueHip=[&](void*,void*,ID3D12CommandQueue*){proof=runtime.Run();return failure==3?1:0;};
 api.getInfo=[&](void*,MochizukiNrInfo* out){*out=proof;out->model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;out->model_generation=2;out->model_settings_generation=3;out->fast_frame_id=b.data.identity.frame;if(failure==1)out->fast_real_passes=0;return 0;};
 LmxxfBackend backend;backend.api=&api;
 auto submit=[&] {
  b.data.identity.frame=modelFrame++;b.tail.actions.clear();b.applyModel=failure!=2;
  bool motionForwarded=false;const auto apiReset=RuntimeReset(b.f,temporalEnabled,&motionForwarded);
  lastRuntimeReset=RuntimePreparedReset(motionForwarded,apiReset,runtimePending);runtime.job.reset=lastRuntimeReset;
  backend.pendingJobInfo.cmd=&b.game;backend.pendingJobInfo.job=&backend;backend.pendingJobInfo.producerSubmitted=false;
  return backend.SubmitGameLists(&b.game,&b.queue,&b.inputs,&b.outputs,true,[&](const auto* current){return b.Finish(current);});
 };
 record();Expect(RuntimeReset(b.f)==0,"ordinary no-gap A does not request runtime reset");
 Expect(StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"B duplicate is suppressed");
 Expect(submit(),"A's pending real proof stays valid after B gap");
 Expect(b.stageHistoryGap!=b.stageHistoryAcceptedGap,"A's late accepted commit cannot consume B gap");
 pool.Recycled(&b.game);record();
 Expect(RuntimeReset(b.f)==1,"gap reaches actual f.reset to fi.reset propagation");
 if(failedNext) {
  failure=failedNext;Expect(!submit(),"failed/no-work or network-only next input does not admit effects");
  Expect(b.stageHistoryGap!=b.stageHistoryAcceptedGap,"failed/no-work/network-only work retains reset gap");
  pool.Recycled(&b.game);record();failure=0;
  Expect(RuntimeReset(b.f)==1,"reset request persists for next recorded model after refusal");
 }
 if(newerDuplicate)Expect(StartStageInput(pool,&b.game,&stage,b.runSerial,b.stageHistoryGap),"new duplicate arrives after reset frame was captured");
 temporalEnabled=!nonTemporalReset;
 Expect(submit(),"C actual reset-bearing model is accepted");
 if(nonTemporalReset)Expect(PendingReasons(runtimePending)&&!lastRuntimeReset,"accepted non-temporal C retains runtime reset even when its bridge gap is consumed");
 Expect((b.stageHistoryGap==b.stageHistoryAcceptedGap)==!newerDuplicate,"only matching captured admitted reset may consume latest gap");
 pool.Recycled(&b.game);record();
 Expect(RuntimeReset(b.f)==unsigned(newerDuplicate),"newer gap survives C; matching C does not reset every following frame");
 temporalEnabled=true;
 Expect(submit(),"following accepted model keeps normal admission");
 Expect(lastRuntimeReset==(nonTemporalReset||newerDuplicate),"following temporal model applies retained or newer reset only when needed");
 pool.Recycled(&b.game);record();Expect(RuntimeReset(b.f)==0,"consecutive accepted no-gap model is not reset again");
}
void NativeOwnershipCases(){
 NativePool pool;for(auto& s:pool.slots)s=std::make_unique<NativePool::Slot>();
 ID3D12CommandList game{1},other{2};ID3D12CommandQueue first,alias,foreign,compute;alias.alias=&first;compute.type=D3D12_COMMAND_LIST_TYPE_COMPUTE;
 auto& a=*pool.slots[0];auto& b=*pool.slots[1];auto& c=*pool.slots[2];a.game=&game;b.game=&other;
 Expect(!pool.Begin(c,&compute),"actual non-DIRECT queue cannot execute private DIRECT lists");
 Expect(pool.Begin(a,&first),"actual DIRECT queue reserves private work");
 Expect(!pool.Begin(b,&foreign),"foreign queue rejected while older private work lacks covering signal");
 Expect(pool.Begin(c,&alias),"COM identity aliases remain same queue");
 ID3D12CommandList* list=&game;pool.Submitting(&first,1,&list);pool.Submitted(&first,1,&list);
 Expect(a.storage.signaled==1&&!a.inFlight&&!a.state.lifetime.CanReuse(1),"production signal alone is not list recycle proof");
 pool.Submitting(&alias,1,&list);pool.Submitted(&alias,1,&list);Expect(a.storage.signaled==2,"production repeated game submission extends covering fence");
 pool.Recycled(&game);Expect(!a.state.lifetime.CanReuse(1)&&a.state.lifetime.CanReuse(2),"production replay + recycle need latest completion");
 b.state={};b.state.lifetime.Record(1);b.state.lifetime.Seal(1);c.storage.completed=99;c.state.lifetime.target=1;c.inFlight=false;
 a.storage.completed=2;Expect(pool.Begin(b,&foreign),"foreign queue can start after all prior private work completed");
 list=&other;foreign.failSignal=true;pool.Submitting(&foreign,1,&list);pool.Submitted(&foreign,1,&list);pool.Recycled(&other);
 Expect(!b.state.lifetime.CanReuse(999),"actual failed owner Signal permanently quarantines slot");
 NativePool batch;for(unsigned i=0;i<2;++i)batch.slots[i]=std::make_unique<NativePool::Slot>();
 batch.slots[0]->game=&game;batch.slots[1]->game=&other;ID3D12CommandList* batchLists[]{&game,&other};
 batch.Submitting(&first,2,batchLists);Expect(batch.Begin(*batch.slots[0],&first),"same actual batch identity cannot suppress positive work due to another fallback lease");
 NativePool raced; raced.slots[0]=std::make_unique<NativePool::Slot>();auto& r=*raced.slots[0];r.game=&game;
 list=&game;raced.Submitting(&first,1,&list);raced.Recycled(&game);
 Expect(!NativePool::Reusable(r),"Reset between logical return and notification cannot recycle unconfirmed resources");
 raced.Submitted(&first,1,&list);Expect(r.storage.signaled==1&&!NativePool::Reusable(r),"covering signal still records after racing Reset");
 r.storage.completed=1;Expect(NativePool::Reusable(r),"racing Reset plus actual later completion permits reuse");
 NativePool throwing;throwing.slots[0]=std::make_unique<NativePool::Slot>();auto& t=*throwing.slots[0];t.game=&game;
 throwing.Submitting(&first,1,&list);throwing.Recycled(&game);first.throwSignal=true;
 try {throwing.Submitted(&first,1,&list);}catch(...){}first.throwSignal=false;
 Expect(t.inFlight&&!NativePool::Reusable(t),"notification exception preserves unconfirmed resources after Reset");
 throwing.Submitted(&first,1,&list);t.storage.completed=999;Expect(!NativePool::Reusable(t),"later signal cannot launder failed notification across reset/generation");
 PersonProof capture;capture.captures[0].list=&game;capture.captures[1].list=&other;capture.captures[1].state=PersonProof::Capture::Submitted;
 Expect(!capture.submissionProofOnly,"legacy person path default remains unchanged");capture.RequireSubmissionProof();Expect(capture.submissionProofOnly,"owned pre-SR opts into fence proof");
 capture.CancelRecorded(&game);capture.CancelRecorded(&other);Expect(capture.captures[0].state==PersonProof::Capture::Free&&capture.captures[1].state==PersonProof::Capture::Submitted,"discard clears only never-executed person capture");
 using AmdPreSr::PreSrSubmission::SourceSdr;
 Expect(SourceSdr(true,false,0)&&SourceSdr(true,false,1),"own valid NGX SDR admits regardless other display state");
 Expect(!SourceSdr(false,false,0)&&!SourceSdr(true,true,1)&&!SourceSdr(true,false,2)&&!SourceSdr(true,false,3),"unknown/HDR/explicit linear/PQ source never borrows display SDR");
}
using ID3D12GraphicsCommandList=Command;
using HRESULT=int;constexpr int S_FALSE=1;
#define LOG_WARN(...) ((void)0)
#define __uuidof(type) 1
struct ILogicalCommandList {
 virtual ID3D12CommandList* UnsplitNativeList()=0;
 virtual HRESULT ExecuteOnWithBetween(ID3D12CommandQueue*,void(*)(ID3D12CommandQueue*,void*),void*)=0;
 virtual void Release()=0;
};
// Depth ownership has its own production-source tests. Preserve the real raw
// submission at this external boundary so this fixture still detects reordered,
// missing or duplicated pre-SR producer/consumer batches.
namespace Dx12SceneDepth {
template<class Execute>
void PhysicalExecute(ID3D12CommandQueue* q,UINT count,ID3D12CommandList* const* lists,Execute raw) {
 raw(q,count,lists);
}
}
// Native independent-queue fence ownership has its own FrameLifecycle tests.
// Keep CompleteSlSubmission and the real Streamline Before/After recording book
// here; this boundary supplies only its separate native fence receipt storage,
// without executing, dropping, reordering or duplicating a command batch.
namespace FrameLifecycle::Dx12 {
struct SubmissionPoint {ID3D12CommandQueue* queue=nullptr;};
using FencePoint=SubmissionPoint;
struct TimelineBoundary {SubmissionPoint Signal(ID3D12CommandQueue* queue){return {queue};}};
struct RecordingBoundary {
 void Submitting(std::uintptr_t,std::uint64_t){}
 void Unproven(std::uintptr_t,std::uint64_t){}
 void Submitted(std::uintptr_t,std::uint64_t,const SubmissionPoint&) {}
};
// Generic native resource lifetime is exercised by test_gpu_uses103 and the
// actual physical/logical-hook fixture. This pre-SR oracle observes commands.
struct GpuUseTracker103 {
 struct Submission{explicit operator bool()const{return false;}};
 template<class F>Submission Before(std::size_t,F,bool,ID3D12CommandQueue*){return {};}
 void Unproven(const Submission&){}
 void Submitted(const Submission&,const SubmissionPoint&){}
};
inline GpuUseTracker103& Uses(){static GpuUseTracker103 value;return value;}
inline TimelineBoundary& Timelines(){static TimelineBoundary value;return value;}
inline RecordingBoundary& Recordings(){static RecordingBoundary value;return value;}
}
namespace DlssNr::Submission::Hooks {
 using BetweenFn=void(*)(ID3D12CommandQueue*,ID3D12CommandList*,void*);
 using BetweenCallback=void(*)(ID3D12CommandQueue*,void*);
 using PFN_ExecuteCommandLists=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*);
 inline std::recursive_mutex& g_executeMu = DlssNr::Submission::g_submissionMutex104;
 inline std::atomic<unsigned> g_unsplitProxySubmissions=0,g_submissionFailures=0;
#include "expanded.inc"
}
struct Logical:ID3D12CommandList,ILogicalCommandList {
 ID3D12CommandList* producer;ID3D12CommandList* continuation;
 Logical(ID3D12CommandList* p,ID3D12CommandList* c=nullptr):producer(p),continuation(c){}
 int QueryInterface(int,void** out)override{*out=static_cast<ILogicalCommandList*>(this);return 0;}
 ID3D12CommandList* UnsplitNativeList()override{return continuation?nullptr:producer;}
 HRESULT ExecuteOnWithBetween(ID3D12CommandQueue* q,void(*between)(ID3D12CommandQueue*,void*),void* context)override{
  DlssNr::Submission::Raw(q,1,&producer);if(between)between(q,context);DlssNr::Submission::Raw(q,1,&continuation);return 0;
 }
 void Release()override{}
};
void ExpandedCases(){
 using namespace DlssNr::Submission;ID3D12CommandList a{1},b{2},c{3},p{4},middle{5},tail{6},last{7};Logical unsplit{&b},split{&p,&tail};
 ID3D12CommandList* lists[]{&a,&unsplit,&c,&split,&last};ID3D12CommandQueue q;
 Hooks::BatchNotifications notifications{
  +[](ID3D12CommandQueue* queue,UINT,ID3D12CommandList* const*){queue->executions.push_back(0);},
  +[](ID3D12CommandQueue* queue,UINT,ID3D12CommandList* const*){
   const bool free=std::async(std::launch::async,[]{if(!Hooks::g_executeMu.try_lock())return false;Hooks::g_executeMu.unlock();return true;}).get();
   Expect(!free,"actual after notification remains within ordered execute mutex");queue->executions.push_back(8);
  }};
 Hooks::ExecuteExpanded(&q,5,lists,+[](ID3D12CommandQueue* queue,ID3D12CommandList*,void* context){auto* list=static_cast<ID3D12CommandList*>(context);Raw(queue,1,&list);},&middle,&Raw,&notifications);
 Expect(q.executions==std::vector<unsigned>({0,1,2,3,4,5,6,7,8}),"actual expanded game/owned/continuation submits exactly once with before/after order");
 Expect(q.batches.front()==3&&q.batches.back()==1,"ordinary and unsplit lists keep contiguous batch/resource-decay semantics");
}

namespace Cut {
inline int splitRc=0;
inline unsigned splitCalls=0;
inline HRESULT TrySplitAtEvaluate(Command* c){++splitCalls;Expect(c->id==1,"actual FinishRecord splits game identity, not native producer");return splitRc;}
inline void ArmBetweenSlot(){}
}
struct RecordingApi {
 struct Table {
  int (*RecordInputs)(void*,void*,void*)=nullptr;
  int (*RecordOutputs)(void*,void*,void*)=nullptr;
  int (*CancelUnsubmitted)(void*,void*)=nullptr;
  int (*ResetHistory)(void*)=nullptr;
  Cut::EnqueueHipFn EnqueueHip=nullptr;
  Cut::GetLastErrorFn GetLastError=nullptr;
 }table;
};
class Recorder {
public:
 struct GameRecording {Command* game;Command* outputs;std::function<void(ID3D12CommandQueue*)> submit;};
 RecordingApi* api;void* session=this;ID3D12CommandQueue* queue=nullptr;std::mutex jobMutex;
 struct{void* job=nullptr;ID3D12CommandList* cmd=nullptr;bool producerSubmitted=false;LmvEvidence::Correlation evidence{};}pendingJobInfo;
 std::atomic<bool> exiting=false;bool cancelling=false;
 std::atomic<ID3D12CommandList*>pendingList{nullptr};
 struct GuideBoundary{void Recycled(ID3D12CommandList*){}};GuideBoundary* guides=nullptr;
 void SetStatus(const char*){}void InvalidateFastInfo(unsigned){}
 ID3D12Resource* FinishRecord(Command*,void*,void*,GameRecording*);
 void ListRecycled(ID3D12CommandList*);
};
#include "record.inc"
struct RecordingState {unsigned input=0,output=0,cancel=0,called=0,reset=0;bool failInput=false,failOutput=false;};
void RecordCases(){
 for(unsigned failure=0;failure<=5;++failure){
  RecordingState state;state.failInput=failure==1;state.failOutput=failure==2;
  RecordingApi api;
  api.table.RecordInputs=+[](void* s,void*,void* c){auto& st=*static_cast<RecordingState*>(s);++st.input;Expect(static_cast<Command*>(c)->id==2,"runtime RecordInputs is absent from replayable game list");return st.failInput?1:0;};
  api.table.RecordOutputs=+[](void* s,void*,void* c){auto& st=*static_cast<RecordingState*>(s);++st.output;Expect(static_cast<Command*>(c)->id==3,"mandatory runtime outputs recorded only on owned list");return st.failOutput?1:0;};
  api.table.CancelUnsubmitted=+[](void* s,void*){++static_cast<RecordingState*>(s)->cancel;return 0;};
  api.table.ResetHistory=+[](void* s){++static_cast<RecordingState*>(s)->reset;return 0;};
  api.table.EnqueueHip=+[](void*,void*,void*)->int32_t{return 0;};
  Recorder backend;backend.api=&api;backend.session=&state;
  Command game,input,output;game.id=1;input.id=2;output.id=3;
  input.failClose=failure==3;output.failClose=failure==4;Cut::splitRc=failure==5?S_FALSE:0;
  ID3D12Resource privateResult;Recorder::GameRecording recording{&game,&output,[&](auto*){++state.called;}};
  auto* result=backend.FinishRecord(&input,&state,&privateResult,&recording);
  Expect((result!=nullptr)==!failure,"record/split failure never publishes private output as usable game input");
  Expect(state.called==0,"Record only arms actual-submit callback");
  ID3D12CommandQueue q;Cut::BetweenThunk(&q,&game,nullptr);
  Expect(state.called==unsigned(!failure)&&state.cancel==unsigned(failure!=0),"successful record enqueues only at real boundary; every partial failure cancels");
  if(!failure) {
   backend.pendingJobInfo.producerSubmitted=true;backend.ListRecycled(&game);
   Expect(state.cancel==0&&backend.pendingJobInfo.job,"actual Reset cannot cancel submitted private producer before ordered retirement");
   backend.pendingJobInfo.producerSubmitted=false;backend.ListRecycled(&game);
   Expect(state.cancel==1&&state.reset==1&&!backend.pendingJobInfo.job,"actual unsubmitted Reset cancels and invalidates runtime history");
  }
  Cut::ClearPendingEnqueue();
 }
 Cut::splitRc=0;
}
namespace CancellationRuntime {
struct Session {
 std::mutex jobMutex;
 struct {unsigned state=0;uint64_t fastAttempt=0;} job;
 uintptr_t jobGen=1,orphanGen=0;bool orphaned=false;
 DlssNr::MochizukiFast::Telemetry fastTelemetry;
 MochizukiCompletion::PendingReset resetPending{0};
};
void* JobHandle(uintptr_t generation){return reinterpret_cast<void*>(generation);}
#include "runtime-cancel.inc"
}
void CancelledTransitionCases(){
 using namespace DlssNr::Backend;
 using namespace CancellationRuntime;
 for(const auto target:{Kind::Daniel,Kind::Off}) {
  NativePool pool;pool.slots[0]=std::make_unique<NativePool::Slot>();auto& slot=*pool.slots[0];
  Command game,input,output,other;game.id=1;input.id=2;output.id=3;slot.game=&game;
  Session session;session.job.state=LMXXF_NR_JOB_PREPARED;
  RecordingApi api;
  api.table.RecordInputs=+[](void* s,void*,void*){static_cast<Session*>(s)->job.state=LMXXF_NR_JOB_PRODUCER_SUBMITTED;return 0;};
  api.table.RecordOutputs=+[](void* s,void*,void*){static_cast<Session*>(s)->job.state=LMXXF_NR_JOB_CONSUMER_COMPLETE;return 0;};
  api.table.CancelUnsubmitted=&CancelUnsubmitted;api.table.ResetHistory=&ResetHistory;
  api.table.EnqueueHip=+[](void*,void*,void*)->int32_t{return 0;};
  Recorder backend;backend.api=&api;backend.session=&session;
  unsigned submissions=0;
  Recorder::GameRecording recording{&game,&output,[&](auto*){++submissions;}};
  ID3D12Resource result;
  slot.runtimeRecorded=backend.FinishRecord(&input,JobHandle(session.jobGen),&result,&recording)!=nullptr;
  Expect(slot.runtimeRecorded&&backend.pendingJobInfo.job,"cancel regression records actual runtime job before switching");
  Live::Owner owner;owner.Follow({1,1});
  owner.Advance({Kind::Mochizuki,1},true,[](auto){return Live::Preparation::Ready;});
  const auto advance=[&]{return owner.Advance({target,2},pool.Quiescent(),[](auto){return Live::Preparation::Ready;});};
  Expect(!advance()&&owner.Draining(),"unsubmitted live recording initially blocks target transition");
  backend.ListRecycled(&other);pool.Recycled(&other);
  Expect(backend.pendingJobInfo.job&&!pool.Quiescent(),"unrelated list Reset does not establish cancellation");
  // CommandListProxy only emits these two ordered notifications after a
  // successful native Reset or final Release. No between callback has run.
  backend.ListRecycled(&game);pool.Recycled(&game);
  Expect(!submissions&&!backend.pendingJobInfo.job&&session.job.state==LMXXF_NR_JOB_RETIRED,
      "actual backend and runtime cancellation retire a never-executed job");
  Expect(session.orphaned&&session.orphanGen==session.jobGen&&PendingReasons(session.resetPending),
      "runtime keeps its own conservative recorded-resource retention and history reset");
  Expect(!slot.submitted&&!slot.inFlight&&!slot.state.lifetime.target&&slot.state.lifetime.CanReuse(0),
      "successful exact recycle proves never-submitted slot reusable without a fabricated fence");
  Expect(pool.Quiescent(),"cancelled unsubmitted slot no longer vetoes transition");
  Expect(advance()&&owner.Active()==target&&!owner.Draining(),"real owner accepts prepared target or Off after cancellation");
  ID3D12CommandQueue queue;Cut::BetweenThunk(&queue,&game,nullptr);
  Expect(submissions==0,"cancelled game recording cannot enqueue model work later");
  Cut::ClearPendingEnqueue();
 }
 // Cancellation evidence cannot replace submission/covering-fence proof.
 for(unsigned failure=0;failure<9;++failure) {
  NativePool pool;pool.slots[0]=std::make_unique<NativePool::Slot>();auto& s=*pool.slots[0];
  Command game;s.game=&game;s.runtimeRecorded=true;pool.Recycled(&game);
  if(failure==0)s.inFlight=true;
  if(failure==1)s.submitted=true;
  if(failure==2)s.state.lifetime.Poison();
  if(failure==3)s.state.lifetime.sealed=false;
  if(failure==4){s.state.lifetime.requiredMask=3;s.state.lifetime.resetMask=1;}
  if(failure==5)s.state.lifetime.requiredMask=0;
  if(failure==6)s.state.lifetime.recorded=false;
  if(failure==7){s.state.lifetime.target=2;s.storage.completed=1;}
  if(failure==8){s.state.lifetime.target=2;s.storage.completed=UINT64_MAX;}
  Expect(!pool.Quiescent(),"in-flight/submitted/poisoned/unsealed/partial/unknown/uncompleted evidence still blocks switching");
 }
 NativePool completed;completed.slots[0]=std::make_unique<NativePool::Slot>();auto& s=*completed.slots[0];
 s.runtimeRecorded=true;s.submitted=true;s.state.lifetime.Signal(3,true);s.storage.completed=3;
 Expect(!s.state.lifetime.CanReuse(3)&&completed.Quiescent(),"completed submitted slot permits transition while replayable copies stay retained");
 s.inFlight=true;Expect(!completed.Quiescent(),"replay in flight remains protected despite a completed older fence");
 // Quiescent must include set-aside late-reset slots, not only the three-slot ring.
 NativePool parked;parked.parked.push_back(std::make_unique<NativePool::Slot>());
 auto& late=*parked.parked.back();Command lateGame;late.game=&lateGame;late.runtimeRecorded=true;late.parked=true;
 Expect(!parked.Quiescent(),"pending set-aside recording blocks switching");parked.Recycled(&lateGame);
 Expect(parked.Quiescent(),"proven cancelled set-aside recording cannot strand a model switch");
}
struct Options {unsigned cap=3,passes=2,fault=0,infoBytes=728;bool exportPresent=true,epochStale=false,sourceChange=false,serialGap=false;bool apply=true,enqueue=true,submit=true,foveated=false,allow=true,failClose=false,failEffect=false;};
void GameCase(Options options={}) {
 Producer runtime;runtime.core.observed={14,options.passes>0,options.passes};runtime.job.controls.apply_model=options.apply;
 Api api;MochizukiNrInfo proof{};unsigned enqueues=0,cancels=0;
 if(options.exportPresent)api.getFeatures=[&]{return options.cap;};
 api.table.CancelUnsubmitted=[&](void*,void*){++cancels;return 0;};
 api.table.EnqueueHip=[&](void*,void*,ID3D12CommandQueue*){++enqueues;proof=runtime.Run(options.submit);return options.enqueue?0:1;};
 api.getInfo=[&](void*,MochizukiNrInfo* out){*out=proof;out->model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;out->model_generation=2;out->model_settings_generation=3;
  if(options.fault==1)--out->model_generation;if(options.fault==2)--out->model_settings_generation;
  if(options.fault==3)--out->fast_frame_id;if(options.fault==4)out->fast_observed_tick=99;
  out->struct_size=options.infoBytes;if(options.fault==5)out->struct_size=616;if(options.fault==6)out->building=1;
  if(options.fault==7)out->failed=1;if(options.fault==8)out->model_identity_flags=0;
  return options.fault==9?1:0;};
 Bridge b;b.applyModel=options.apply;b.foveated=options.foveated;b.personWanted=!options.foveated;
 if(options.passes<=1)b.data.first=nullptr; // a single actual pass exports no separate first-pass image
 if(options.epochStale)++b.preSrEpoch;if(options.sourceChange)b.preSrHistorySource=nullptr;if(options.serialGap)b.preSrHistorySerial=8;
 b.tail.failClose=options.failClose;b.residualStorage.fail=options.failEffect;
 LmxxfBackend backend;backend.api=&api;backend.pendingJobInfo.cmd=&b.game;
 ID3D12CommandList* list=&b.game;DlssNr::Submission::Raw(&b.queue,1,&list);
 bool accepted=false;
 // The actual callback contract takes bridge first; the actual backend function
 // owns jobMutex only after that. No callback may acquire frameMutex inside it.
 std::mutex frameMutex;
 try {std::lock_guard frame(frameMutex);accepted=backend.SubmitGameLists(&b.game,&b.queue,&b.inputs,&b.outputs,options.allow,[&](const MochizukiNrInfo* p){return b.Finish(p);});}
 catch(...){b.preSrHistory={};}
 if(!accepted)b.preSrHistory={};
 list=&b.consumer;DlssNr::Submission::Raw(&b.queue,1,&list);
 const bool admitted=options.cap&2 && options.exportPresent && !options.epochStale && options.passes && options.apply && options.enqueue && options.submit && !options.fault && options.allow && !options.failClose && !options.failEffect;
 Expect(accepted==admitted,"actual game callback acceptance matches current submit proof");
 Expect((b.seen!=b.source.pixel)==admitted,"pre-recorded SR address sees admitted output or current original fallback");
 Expect(b.owned.stable.alpha==b.source.alpha,"stable writer preserves alpha");
 Expect(enqueues==unsigned(options.allow)&&cancels==unsigned(!options.allow),"actual queue rejection cancels before private producer");
 if(options.allow)Expect(b.queue.executions.size()>=4&&b.queue.executions[1]==2&&b.queue.executions[2]==3,"native producer and mandatory outputs run before continuation even on drop/reject");
 if(!admitted && !options.failClose && !options.failEffect)Expect(!b.personStorage.recorded&&!b.residualStorage.recorded&&!b.postLut.effect.recorded&&!b.fov.recorded,"network-only/fallback never records person/residual/LUT/unwarp");
 if(admitted){Expect(b.residualStorage.blended==(options.passes==2 && !options.sourceChange && !options.serialGap),"real pass discontinuity blocks prior residual before Record");Expect(b.postLut.effect.recorded==1,"positive case keeps configured LUT");if(!options.foveated)Expect(b.personStorage.firstSeen==(options.passes>1?&b.first:&b.network),"person consumes retained reference for actual observed pass count");}
 // A legal replay runs only game source-copy + SR continuation. It cannot
 // enqueue again, replay private output copies, or consume stale neural pixels.
 const unsigned before=enqueues; b.source.pixel=42;
 list=&b.game;DlssNr::Submission::Raw(&b.queue,1,&list);list=&b.consumer;DlssNr::Submission::Raw(&b.queue,1,&list);
 Expect(b.seen==42&&enqueues==before,"replay refreshes stable destination from original current source without private work");
}
void PresentInfoPrefixCases(){
 MochizukiNrInfo proof{};proof.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;
 proof.model_generation=2;proof.model_settings_generation=3;
 proof.fast_frame_id=8;proof.fast_observed_tick=101;proof.fast_real_passes=1;
 const AmdPresentExperimental::FrameIdentity expected{1,2,2,3,8};
 for(const unsigned bytes:{616u,624u,728u}){
  proof.struct_size=bytes;
  Expect(AmdPresentExperimental::AdmittedModel(expected,&proof,100)==(bytes>=624),
         "Present proof must keep the published 624-byte prefix and reject shorter layouts");
 }
}
void SourceFlagCases(){
 struct Feature{unsigned GetFeatureFlags(){return 0;}} globalSdr;
 struct State{Feature* currentFeature;static State& Instance(){static State state;return state;}};
 State::Instance().currentFeature=&globalSdr;
 for(unsigned kind=0;kind<3;++kind){
  struct Params{bool known;unsigned value;int Get(int,unsigned* flags){if(!known)return 1;*flags=value;return 0;}} storage{kind!=0,kind==2?1u:0u};
  auto* params=&storage;unsigned flags=0;
  constexpr int NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags=1,NVSDK_NGX_Result_Success=0;
#include "source-flags.inc"
  const bool sdr=AmdPreSr::PreSrSubmission::SourceSdr(sourceFlagsKnown,(flags&1u)!=0,0);
  Expect(sdr==(kind==1),"actual direct params flags authorize own SDR; unrelated global SDR cannot supply missing source proof");
  if(kind==0)Expect(haveFlags&&!sourceFlagsKnown,"legacy exposure/motion fallback remains separate from transfer proof");
 }
}
void RetirementCases(){
 using namespace AmdPreSr::PreSrSubmission;
 ReservationRing ring;std::array<State,3> slots;std::array<uint64_t,3> completed{};
 for(unsigned i=0;i<3;++i){auto& state=slots[ring.next];Expect(ring.ReadyNext([&](unsigned j){return slots[j].lifetime.CanReuse(completed[j]);}),"free FIFO reservation");state.lifetime.Record(1);state.lifetime.Seal(1);Expect(state.Begin()&&!state.Begin(),"each reservation permits exactly one attempt including failures");state.lifetime.Signal(1,true);ring.Advance();}
 // Foreign queues finish failed attempts rapidly; old producer stays pending.
 for(unsigned j=1;j<3;++j){slots[j].lifetime.Reset(1,true);completed[j]=1;}
 for(unsigned retry=0;retry<1000;++retry)Expect(!ring.ReadyNext([&](unsigned j){return slots[j].lifetime.CanReuse(completed[j]);}),"foreign/rejected retry cannot skip oldest fence and lap descriptors");
 slots[0].lifetime.Reset(1,true);Expect(!slots[0].lifetime.CanReuse(0),"Reset is not completion");
 completed[0]=1;Expect(ring.ReadyNext([&](unsigned j){return slots[j].lifetime.CanReuse(completed[j]);}),"covering fence plus reset permits reuse");
 slots[0]={};slots[0].lifetime.Record(1);slots[0].lifetime.Seal(1);slots[0].lifetime.Signal(2,true);slots[0].lifetime.Signal(3,true);slots[0].lifetime.Reset(1,true);
 Expect(!slots[0].lifetime.CanReuse(2)&&slots[0].lifetime.CanReuse(3),"latest legal replay fence governs stable destination lifetime");
 slots[0].lifetime.Signal(4,false);Expect(!slots[0].lifetime.CanReuse(UINT64_MAX)&&!slots[0].lifetime.CanReuse(999),"failed/removed fence never releases resources");
 State cancel;cancel.lifetime.Record(1);cancel.lifetime.Seal(1);cancel.lifetime.Reset(1,true);Expect(!cancel.Begin()&&cancel.lifetime.CanReuse(0),"unsubmitted cancel allows release only after list recycle");
}
void CutCases(){
 ID3D12CommandList game{1},other{2};ID3D12CommandQueue q;
 int calls=0;auto enqueue=+[](void*,void*,void*)->int32_t{return 0;};
 auto arm=[&](ID3D12CommandList* list,void* job,std::function<void(ID3D12CommandQueue*)> callback){
  Cut::SetPendingEnqueue(&game,job,enqueue,nullptr,list,&q,std::move(callback));
 };
 arm(&game,&game,[&](auto*){++calls;Expect(Cut::Pending().mutex.try_lock(),"between callback runs outside Pending mutex");Cut::Pending().mutex.unlock();Cut::BetweenThunk(&q,&game,nullptr);});
 Cut::BetweenThunk(&q,&other,nullptr);Expect(calls==0,"unrelated game list cannot consume job");
 Cut::BetweenThunk(&q,&game,nullptr);Cut::BetweenThunk(&q,&game,nullptr);Expect(calls==1,"actual between thunk is one-shot including recursive/replayed submission");
 arm(&game,&game,[&](auto*){++calls;});Cut::ClearPendingEnqueueIf(&game,&game);Cut::BetweenThunk(&q,&game,nullptr);Expect(calls==1,"cancelled recording never runs deferred work");
 arm(&game,&other,[&](auto*){++calls;});Cut::ClearPendingEnqueueIf(&game,&game);Cut::BetweenThunk(&q,&game,nullptr);Expect(calls==2,"old cancellation cannot erase new generation");
 std::mutex frame;LmxxfBackend backend;std::atomic<bool> entered=false;
 frame.lock();arm(&game,&game,[&](auto*){entered=true;std::lock_guard lock(frame);std::lock_guard job(backend.jobMutex);});
 auto running=std::async(std::launch::async,[&]{Cut::BetweenThunk(&q,&game,nullptr);});
 while(!entered.load())std::this_thread::yield();
 const bool available=backend.jobMutex.try_lock();Expect(available,"callback waiting for frame never holds backend job mutex");if(available)backend.jobMutex.unlock();
 frame.unlock();Expect(running.wait_for(std::chrono::seconds(1))==std::future_status::ready,"record/callback lock ordering completes");running.get();
}
#ifdef PRE_SR_LEGACY_BASELINE
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
constexpr int DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709=0;
namespace LemmyLut {bool AdmitSdr(bool after,bool valid,bool hdr,bool outputKnown,bool sdr){return after?outputKnown&&sdr:valid&&!hdr&&(!outputKnown||sdr);}}
namespace DlssNr::Person {struct WorkerType {int Latest(){return 0;}};inline WorkerType& Worker(){static WorkerType w;return w;}}
struct State {struct{bool valid=true;int dxgiColorSpace=0;}outputColorSpace;static State& Instance(){static State s;return s;}};
constexpr unsigned NVSDK_NGX_DLSS_Feature_Flags_IsHDR=1;
void LegacyCase(bool networkOnly,bool foveated){
 Bridge fixture;auto* cmd=fixture.effects;auto f=fixture.f;auto* person=fixture.person;auto* stabilizer=fixture.stabilizer;auto& postLut=fixture.postLut;
 auto* replacement=&fixture.network;fixture.network=fixture.source;
 bool personWanted=!foveated,personReady=true,jitteredMotion=false,afterUpscale=false,stabilizerFailed=false,haveFlags=true;
 unsigned personPasses=3,flags=0;uint64_t runSerial=10,lastPersonSerial=9,lastStabilizedSerial=9,now=100,lastPersonTick=99,lastStabilizedTick=99;
 PersonSettings personSettings;
 struct Backend{ID3D12Resource* first;ID3D12Resource* FirstPass(){return first;}} backend{&fixture.first};auto* b=&backend;
 struct Option{float value;float value_or_default(){return value;}};
 struct {Option MochizukiStabilizerStrength{1},MochizukiStabilizerThreshold{1};}cfg;
 if(foveated)replacement=fixture.fov.Unwarp(cmd,f,replacement);
#include "legacy-effects.inc"
 // This is the actual old pointer chosen before enqueue; runtime fallback has
 // already been copied to private output and effects execute afterwards.
 auto* recordedSrAddress=replacement;fixture.tail.Run();
 std::fprintf(stderr,"legacy baseline networkOnly=%d foveated=%d source=%.0f SR=%.0f\n",networkOnly,foveated,fixture.source.pixel,recordedSrAddress->pixel);
 Expect(recordedSrAddress->pixel==fixture.source.pixel,"baseline actual recorded effects corrupt network-only/current fallback before SR");
}
int main(){for(bool only:{false,true})for(bool fov:{false,true})LegacyCase(only,fov);return failures?1:0;}
#else
int main(){
 DlssNr::Submission::NoteRawExecuteCommandLists(&DlssNr::Submission::Raw);
 GameCase();Options o;o.infoBytes=624;GameCase(o);o={};o.foveated=true;GameCase(o);o={};o.apply=false;GameCase(o);o={};o.enqueue=false;GameCase(o);o={};o.submit=false;GameCase(o);o={};o.cap=1;GameCase(o);o={};o.passes=0;GameCase(o);o.passes=1;GameCase(o);o={};o.allow=false;GameCase(o);o={};o.failClose=true;GameCase(o);o={};o.failEffect=true;GameCase(o);
 for(unsigned i=1;i<=9;++i){o={};o.fault=i;GameCase(o);}
 o={};o.exportPresent=false;GameCase(o);o={};o.epochStale=true;GameCase(o);o={};o.sourceChange=true;GameCase(o);o={};o.serialGap=true;GameCase(o);
 for(bool duplicate:{false,true})for(bool foveated:{false,true})DuplicateHistoryCase(duplicate,foveated);
 for(bool newer:{false,true})for(int failure:{0,1,2,3})RuntimeGapCase(newer,failure);
 RuntimeGapCase(false,0,true);
 RuntimeDeferredResetCase(false);RuntimeDeferredResetCase(true);
 {ID3D12Resource source,depth,motion;Frame f{&source,&depth,&motion};f.reset=true;
 Expect(RuntimeReset(f,false)==1,"explicit reset reaches frame info with temporal disabled");f.motion=nullptr;
 Expect(RuntimeReset(f)==1,"explicit reset reaches frame info without motion");}
 PresentInfoPrefixCases();SourceFlagCases();RetirementCases();CutCases();NativeOwnershipCases();RecordCases();CancelledTransitionCases();ExpandedCases();
 // Precision contract is separate from fallback bit-preservation. Original
 // UNORM receives the admitted FP16 result with one representable-value round.
 for(unsigned bits:{8u,10u}){Bridge b;b.owned.bits=bits;b.network.pixel=.50123;b.owned.Write(b.storage,&b.network,32,32);b.tail.Run();const double step=1./((1u<<bits)-1);Expect(std::abs(b.owned.stable.pixel-b.network.pixel)<=step/2,"admitted original-format UNORM conversion bound");}
 if(!failures)std::puts("pre_sr_admission_140: actual runtime publication -> game submit -> deferred effects/SR, fallback/replay and FIFO fence cases passed");
 return failures?1:0;
}

#endif
