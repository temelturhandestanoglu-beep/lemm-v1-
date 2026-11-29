#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompletion.h"
#include "OptiScaler/dlssnr/amd/NrSourceDetailLifetime.h"
#include "OptiScaler/dlssnr/backend/LegacyFrameHistory.h"
#include <atomic>
#include <cstdio>
#include <functional>
#include <stdexcept>
#include <string>
#include <vector>
#include "frame_admission_140_runtime.h"
unsigned GetTickCount64(){return 101;}
int failures=0;
void Expect(bool ok,const char* why){if(!ok){++failures;std::fprintf(stderr,"FAIL %s\n",why);}}
void Check(int result);
void Check(int result,const char*){Check(result);}
void VkCheck(VkResult result,const char*){if(result!=VK_SUCCESS)throw std::runtime_error("vkQueueSubmit failed");}
namespace nr {void logf(const char*,...) {}}
struct Producer {
 struct {unsigned renoInterleavedPasses=0;} net;
 struct {uint64_t dropSubmitAt=0;} hooks;
 bool inFlight[1]={false};VkFence done[1]={nullptr};
 struct {void* fence=nullptr;} fromVk;
 struct Queue {int Wait(void*,uint64_t){return 0;}} queue;
 bool failSubmit=false;
 VkResult Submit(VkCommandBuffer,uint64_t,uint64_t,VkFence){return failSubmit?VK_ERROR_DEVICE_LOST:VK_SUCCESS;}
 void Submitted(uint64_t,uint64_t){}
 void WriteTiming(VkCommandBuffer,unsigned,unsigned,VkPipelineStageFlagBits){}
 uint64_t timingSerial=0,jobGen=1,timingSession=1,lastInterleavedLog=0;
 MochizukiCompletion::Telemetry<1> completion;
 struct {bool stage=false;} timingIdentity;
 bool timingStage[1]={};
 struct {bool Available()const{return false;}} timingQueries;
 struct PendingTiming {template<class... T>void Submitted(T...) {}} timingPending[1];
 struct { uint32_t family=0; } vk;
 Core core;struct RuntimePtr{Core* p;Core* operator->()const{return p;}Core* get()const{return p;}operator Core*()const{return p;}}runtime{&core};
 DlssNr::MochizukiFast::Telemetry fastTelemetry;
 struct { nr::lemmy_fast::FramePlan fastPlan; uint64_t fastAttempt,frameId=8,modelGeneration=2,settingsGeneration=3;uint32_t resetReasons=0,warmup=0; nr::Controls controls; nr::renodx::Settings reno; bool reset=false,firstPass=false,styleGrade=true;float renoExposure=0,history=0;} job;
 std::atomic<unsigned> dispatches{0};bool cancel=false,stale=false;
#include "reno.inc"
 MochizukiNrInfo Run(bool submitted=true,bool motion=false){
  job.fastAttempt=fastTelemetry.Begin(100,8);fastTelemetry.Prepared(job.fastAttempt,job.fastPlan,100);
  if(cancel)fastTelemetry.Invalidate(MOCHIZUKI_NR_FAST_CANCELLED,101);
  if(stale)fastTelemetry.Begin(101,9);
  VkCommandBuffer c=nullptr;nr::EngineFrame frame{};if(motion)frame.motion.image=reinterpret_cast<VkImage>(1);bool consumed=false;unsigned observedPasses=0;
  struct {bool submitted=false;nr::gpu::Ticket ticket=std::make_shared<nr::gpu::Recording>();} nrRecording;
  const uint64_t call=1;const unsigned slot=0;hooks.dropSubmitAt=submitted?0:call;
  struct {uint64_t produced=1,finished=1;bool submitted=false;} sub;
  auto* producer=&queue;
#include "runtime.inc"
  (void)consumed;MochizukiNrInfo info{};info.struct_size=sizeof info;fastTelemetry.CopyTo(info);return info;
 }
};

constexpr int LMXXF_NR_OK=0;
constexpr unsigned LMXXF_NR_JOB_NR_COMPLETE=3,LMXXF_NR_JOB_CONSUMER_COMPLETE=4,LMXXF_NR_JOB_RETIRED=5;
struct Session {std::mutex jobMutex;struct {unsigned state=LMXXF_NR_JOB_NR_COMPLETE;} job;uintptr_t jobGen=1,retiredGen=0;bool runtimeResourceRetained=true;};
void* JobHandle(uintptr_t gen){return reinterpret_cast<void*>(gen);}
#include "retire.inc"
struct ID3D12CommandList {int id;std::function<void()> execute;};
struct ID3D12Fence{};
#define SUCCEEDED(x) ((x)>=0)
struct ID3D12CommandQueue {int Signal(ID3D12Fence*,uint64_t){return 0;}std::vector<int> executions;void ExecuteCommandLists(int,ID3D12CommandList** list){executions.push_back((*list)->id);if((*list)->execute)(*list)->execute();}};
struct Capture {
 bool accepted=false,active=true;void Fail(const char*){active=false;}bool Active(){return active;}
 template<class F>void Attempt(F f){f();}
 void Submitted(ID3D12CommandQueue*,const MochizukiNrInfo&,bool a){accepted=a;}
};
struct Api {
 struct {
  std::function<int(void*,void*,ID3D12CommandQueue*)> EnqueueHip;
  std::function<int(void*,void*)> Retire,CancelUnsubmitted;
  std::function<void(char*,unsigned)> GetLastError;
 } table;
 std::function<int(void*,MochizukiNrInfo*)> getInfo;
 std::function<unsigned()> getFeatures;
};
class LmxxfBackend {
    bool idleUntracked=false;
    ID3D12CommandQueue* idleQueue=nullptr;
    void TrackIdleQueue(ID3D12CommandQueue* q){idleQueue=q;}
public:
 struct GuideBoundary{template<class...T>void Submitting(T...){}template<class...T>void Submitted(T...){}};
 GuideBoundary* guides=nullptr;
 Api* api=nullptr;void* session=this;
 struct {void* job;ID3D12CommandList* cmd;LmvEvidence::Correlation evidence{};} pendingJobInfo{this,nullptr};
 std::atomic<ID3D12CommandList*> pendingList{nullptr};std::mutex jobMutex;Capture* capture=nullptr;
 void InvalidateFastInfo(unsigned){}void SetStatus(const char*){}
 using BeforeOwnConsumer = void(*)(void*,ID3D12CommandList*,const MochizukiNrInfo*) noexcept;
 struct OwnSubmission {bool producerExecuted=false,consumerExecuted=false,producerSignaled=false;};
 using FinishOwnConsumer=std::function<bool(const MochizukiNrInfo*)>;
 bool SubmitOwnLists(ID3D12CommandQueue*,ID3D12CommandList*,ID3D12CommandList*,BeforeOwnConsumer=nullptr,void* =nullptr,const FinishOwnConsumer& ={},OwnSubmission* =nullptr,ID3D12Fence* =nullptr,std::uint64_t=0);
};
#include "submit.inc"
#include "frame_admission_140_present.h"
void OldRuntimeTest(){
 Producer producer;producer.core.observed={14,true,2};Api api;unsigned retired=0;
 api.table.EnqueueHip=[&](void*,void*,ID3D12CommandQueue*){producer.Run();return LMXXF_NR_OK;};
 api.table.Retire=[&](void*,void*){++retired;return 0;};api.table.CancelUnsubmitted=[](void*,void*){return 0;};
 api.getInfo=[&](void*,MochizukiNrInfo* info){producer.fastTelemetry.CopyTo(*info);return LMXXF_NR_OK;};
 api.getFeatures=[](){return 1u;};
 LmxxfBackend host;host.api=&api;Capture capture;host.capture=&capture;
 ID3D12CommandQueue q;ID3D12CommandList p{1},c{2};bool accepted=false;
 host.SubmitOwnLists(&q,&p,&c,+[](void* ctx,ID3D12CommandList*,const MochizukiNrInfo* info)noexcept{*static_cast<bool*>(ctx)=info&&info->fast_real_passes;},&accepted);
 Expect(!accepted,"full624 positive legacy planned count requires OBSERVED_WORK capability");
 Expect(!capture.accepted,"capture requires observed-work capability");
 Expect(q.executions.size()==2&&retired==1,"rejected image admission still executes output-copy and retires");
}
void EndToEnd(unsigned capability=3,bool exportPresent=true,bool enqueue=true,unsigned passes=2,bool submit=true,bool apply=true,int failure=0,bool hudReject=false,unsigned proofFault=0){
 Producer producer;producer.core.observed={14,passes>0,passes};producer.job.controls.apply_model=apply;producer.cancel=proofFault==7;producer.stale=proofFault==8;
 Api api;Session session;unsigned retired=0;bool quarantined=false;MochizukiNrInfo published{};
 api.table.EnqueueHip=[&](void*,void*,ID3D12CommandQueue*){published=producer.Run(submit);return enqueue?0:1;};
 api.table.Retire=[&](void*,void*){++retired;return Retire(&session,JobHandle(session.jobGen));};api.table.CancelUnsubmitted=[](void*,void*){return 0;};
 api.getInfo=[&](void*,MochizukiNrInfo* info){*info=published;info->model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;info->model_generation=2;info->model_settings_generation=3;
 if(proofFault==1)info->struct_size=392;
 if(proofFault==2)info->fast_frame_id=7;
 if(proofFault==3)info->fast_observed_tick=99;
 if(proofFault==4)info->model_generation=1;
 if(proofFault==5)info->failed=1;
 return proofFault==6?1:0;};
 if(exportPresent)api.getFeatures=[&](){return capability;};
 LmxxfBackend host;host.api=&api;Capture capture;host.capture=&capture;Present present;present.applyModel=apply;
 present.consumer.failClose=failure==2;present.useLayers=hudReject;present.layer.reject=hudReject;
 ID3D12CommandQueue q;ID3D12CommandList p{1};unsigned outputCopies=0;int runtimePixel=10;
 p.execute=[&]{runtimePixel=20;};
 // Pre-recorded output-copy is present before deferred model consumers.
 present.consumer.actions.push_back([&]{++outputCopies;present.network.pixel=runtimePixel;});
 present.consumer.execute=[&]{for(auto& action:present.consumer.actions)action();};
 LmxxfBackend::OwnSubmission outcome;
 try{host.SubmitOwnLists(&q,&p,&present.consumer,nullptr,nullptr,[&](const MochizukiNrInfo* proof){if(failure==1)throw std::runtime_error("record failure");present.Finish(proof);return present.modelAdmitted;},&outcome);present.frameSubmissionUnconfirmed=false;}
 catch(...){quarantined=true;}
 const bool admitted=(capability&2)&&exportPresent&&enqueue&&passes&&submit&&apply&&!proofFault;
 Expect(session.job.state==LMXXF_NR_JOB_RETIRED&&session.runtimeResourceRetained,"production Retire marks generation without releasing pending runtime resources");
 Expect(outcome.producerExecuted&&retired==1,"producer executes and pending runtime job retires on every partial path");
 if(failure){Expect(outputCopies==0,"failed consumer cannot execute its output-copy");Expect(quarantined&&!outcome.consumerExecuted&&q.executions.size()==1&&!present.CanReset(),"record/Close failure keeps unconfirmed frame quarantined");Expect(present.input.Get()->state==3&&present.backPixel.pixel==10,"unexecuted consumer does not restore states or compose");return;}
 Expect(outputCopies==1,"runtime output-copy executes even when image consumers are rejected");
 Expect(outcome.consumerExecuted&&present.input.Get()->state==0&&present.motion.Get()->state==0&&present.depth.Get()->state==0,"fallback executes state restoration");
 Expect(present.modified==(admitted&&!hudReject),"modified agrees with selected final composition including HUD rejection");
 Expect((present.backPixel.pixel!=10)==(admitted&&!hudReject),"actual executed composition agrees with admission");
 Expect(capture.accepted==admitted,"capture shares observed-work acceptance");
 Expect(present.colourObservation.modelRecorded&&present.colourObservation.identityValid,
        "colour observation retains the prepared recording even on failed admission");
 Expect(present.colourObservation.modelAdmitted==admitted,"colour observation separates admission from recording");
 const auto colourGate=AmdPreSr::NrColourGuard::Classify(present.colourObservation);
 Expect((colourGate==AmdPreSr::NrColourGuard::Gate::Eligible)==admitted,"unapplied or rejected model cannot claim colour eligibility");
 if(!admitted)Expect(!present.residualHistory.passes&&!present.lut.recorded&&!present.stabilizer->recorded&&!present.detail.recorded&&!present.colour.recorded,"unproven/network-only skips image effects and resets residual eligibility");
 if(admitted)Expect(present.stabilizer->blend==(passes==2),"actual pass mismatch prevents recorded positive previous-residual blend");
}
void ColourCases(){
 using namespace DlssNr::LegacyFrame;
 SwapchainColor a,b;a.Created(32,32,Format::Rgba8,1);b.Created(32,32,Format::Rgb10,2);
 Expect(SourceSdr(a.source,a.knownSrgb,true),"documented compatible 8-bit source fallback");
 Expect(!SourceSdr(b.source,b.knownSrgb,false),"unknown RGB10 cannot borrow global SDR");
 auto before=a.source;a.Set(false);b.Set(true);
 Expect(a.source.generation>before.generation&&!SourceSdr(a.source,true,true),"explicit non-SDR overrides known/compatible fallback and advances epoch");
 Expect(SourceSdr(b.source,b.knownSrgb,false),"independent explicit SDR10 remains eligible after another chain HDR");
 a.Set(true);b.Set(false);Expect(SourceSdr(a.source,a.knownSrgb,true),"known SDR remains eligible after another chain HDR");
 SwapchainColor c;c.Created(32,32,Format::Rgba8,3);c.Resized(32,32,Format::Rgb10);
 Expect(!c.knownSrgb&&!SourceSdr(c.source,false,false),"compatible 8-bit default cannot leak through resize into unknown10");
 a.Resized(64,32,Format::Rgb10);Expect(a.Matches(64,32,Format::Rgb10),"resize retains explicit same-source SDR decision");
}
void ColourTransitions(){
 Present p;MochizukiNrInfo proof{};proof.struct_size=sizeof proof;
 proof.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;proof.active_model=1;
 proof.model_generation=2;proof.model_settings_generation=3;
 proof.fast_frame_id=8;proof.fast_real_passes=2;proof.fast_observed_tick=100;
 p.Finish(&proof);
 Expect(p.colour.mode.enabled&&p.colour.transitions==1,"eligible job enables palette once");
 p.preparedInfo.prepared_colour_flags=0;
 for(int i=0;i<4;++i)p.Finish(&proof);
 Expect(!p.colour.mode.enabled&&p.colour.transitions==2,"repeated inactive colour does not repeatedly reset palette epoch");
 p.preparedInfo.prepared_colour_flags=1;p.Finish(&proof);
 Expect(p.colour.mode.enabled&&p.colour.transitions==3,"resumed colour reacquires palette once");
 auto& cfg=*Config::Instance();cfg.NrColourGuardManualLock.value=true;
 cfg.NrColourGuardManualLimit.value=2.f;cfg.NrColourGuardLimit.value=.25f;
 p.Finish(&proof);Expect(p.colour.lastManual&&p.colour.lastStrength==2.f,"production Present sends manual flag and independent strong limit");
 cfg.NrColourGuardManualLock.value=false;p.Finish(&proof);
 Expect(!p.colour.lastManual&&p.colour.lastStrength==.25f,"automatic mode retains its own limit");
 cfg.NrColourGuardLimit.value=1.f;
}
int main(){
 ColourTransitions();
 ColourCases();for(unsigned fault=1;fault<=8;++fault)EndToEnd(3,true,true,2,true,true,0,false,fault);
 EndToEnd();EndToEnd(1);EndToEnd(3,false);EndToEnd(3,true,false);EndToEnd(3,true,true,0);EndToEnd(3,true,true,2,false);EndToEnd(3,true,true,2,true,false);EndToEnd(3,true,true,1);EndToEnd(3,true,true,2,true,true,1);EndToEnd(3,true,true,2,true,true,2);EndToEnd(3,true,true,2,true,true,0,true);
 OldRuntimeTest();
 {bool colourRequested=true,knownSdr=false,sourceSdr=false;constexpr unsigned DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709=0;
  struct {bool valid=true;unsigned dxgiColorSpace=0;} cs;
  auto transport=DlssNr::LegacyFrame::Transport::Dx12;
#include "colour.inc"
  Expect(!colourSupported,"another chain global SDR cannot authorize explicit non-SDR source");
 }
 Producer producer;producer.job.controls.passes=3;auto info=producer.Run();
 Expect(info.fast_real_passes==0,"zero observed dispatches must not publish planned positive passes");
 producer.core.observed={14,true,2};info=producer.Run();
 Expect(info.fast_real_passes==2,"exact actual passes distinct from planned 3");
 const auto submittedCompositions=producer.core.submittedCompositions;
 info=producer.Run(false);Expect(!info.fast_real_passes,"dropSubmitAt is not actual submission");
 Expect(producer.core.submittedCompositions==submittedCompositions,"dropSubmitAt cannot mark composition as submitted");
 producer.job.controls.apply_model=false;info=producer.Run();Expect(!info.fast_real_passes,"network-only does not authorize image consumers");
 Stage stage;Producer reno;reno.runtime->reno=&stage;reno.job.reno.passes=3;
 reno.core.observed={28,true,1};info=reno.Run();Expect(info.fast_real_passes==3&&reno.dispatches==84,"Reno exact applied passes, all warmup dispatches retained");
 info=reno.Run(true,true);Expect(info.fast_real_passes==3,"Reno motion engine observes applied output metadata");
 reno.core.observed={28,false,0};info=reno.Run();Expect(!info.fast_real_passes,"Reno callback entry with no applied model work is not a pass");
 stage.skip=true;info=reno.Run();Expect(!info.fast_real_passes&&!reno.dispatches,"skipped zero-strength stage callback has no observed work");
 Producer failed;failed.core.observed={14,true,2};failed.failSubmit=true;
 try{failed.Run();Expect(false,"failed Vulkan submission throws before observed publication");}catch(const std::runtime_error&){}
 info={};failed.fastTelemetry.CopyTo(info);Expect(!info.fast_real_passes,"failed vkQueueSubmit cannot publish positive observed passes");
 Expect(!failed.core.submittedCompositions,"failed Vulkan submit cannot mark composition as submitted");
 if(!failures)std::puts("frame_admission_140: production publication, Reno callback, enqueue, consumer and fallback passed");
 return failures?1:0;
}
