#define HAS_GUIDE_OBSERVED_TICK
#define HAS_GUIDE_SUBMISSION_FLAG
#define B1_ADMISSION_COUNTERS
#define FIXTURE_DETERMINISTIC_HOST_TIMING
#include <vector>
#include "dlssnr/amd/F5AutoFfx.h"
#define HAS_F5_AUTO_FFX115
#include "telemetry/GuideStage.h"
using Lemmylevni::Telemetry::GuideStage;
#include "dlssnr/amd/GuideReadLease.h"
#include "dlssnr/amd/DanielOutputPolicy.h"
#include "dlssnr/backend/LegacyFrameColor.h"
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "dlssnr/amd/MotionEvidence.h"
#include "dlssnr/amd/FlowContinuity.h"
#include "telemetry/ModelIdentity.h"
#include "telemetry/FrameProvenance.h"
#include "dlssnr/amd/PresentContinuity.h"
#include "framegen/xefg/XeFGCutContinuity.h"
#include <functional>
#include <array>
#include <atomic>
#include <mutex>
#include <cstdint>
#include <chrono>
#include <climits>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
using UINT=unsigned;using UINT64=std::uint64_t;
constexpr int E_FAIL=-1;
#define SUCCEEDED(value) ((value)>=0)
#define FAILED(value) ((value)<0)
#define LOG_INFO(...) do{}while(false)
constexpr int LMXXF_NR_OK=0;
namespace NC {enum class Outcome{SubmissionFailed,SubmittedUnknown,SubmittedReal,SubmittedBypass}; uint64_t now=1;uint64_t CpuNowNs(){return now;}uint64_t ElapsedUs(uint64_t since){return (now-since)/1000;}}
UINT64 currentTick=700;UINT64 GetTickCount64(){return currentTick;}
enum {D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
      D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_COPY_DEST};
struct ID3D12Resource {uint64_t recordedSource=0;int state=D3D12_RESOURCE_STATE_COMMON;};
struct Device {};struct Command {unsigned copies=0;void CopyResource(ID3D12Resource* dest,ID3D12Resource* source){
    if(source->state!=D3D12_RESOURCE_STATE_COPY_SOURCE || dest->state!=D3D12_RESOURCE_STATE_COPY_DEST)
        throw std::logic_error("copy in wrong state");
    ++copies;dest->recordedSource=source->recordedSource;
}int closeResult=0;int Close(){return closeResult;}};using ID3D12CommandList=Command;using ID3D12GraphicsCommandList=Command;
void Transition(Command*,ID3D12Resource* resource,int before,int after){
    if(resource->state!=before)throw std::logic_error("wrong snapshot barrier");
    resource->state=after;
}
template<class T> struct Ptr {
    T* pointer=nullptr;Ptr(T* p=nullptr):pointer(p){}T* Get()const{return pointer;}T* operator->()const{return pointer;}
    Ptr& operator=(T* p){pointer=p;return *this;}
    explicit operator bool()const{return pointer!=nullptr;}void Reset(){pointer=nullptr;}
};
// Only the D3D fence, Win32 event and monotonic clock are modeled here.
struct Fence;
struct TestEvent {Fence* fence=nullptr;UINT64 target=0;bool signaled=false;};
using HANDLE=TestEvent*;
constexpr bool TRUE=true,FALSE=false;
inline unsigned GetLastError(){return 5;}
constexpr unsigned WAIT_OBJECT_0=0,WAIT_TIMEOUT=258,WAIT_FAILED=UINT_MAX;
struct {
    bool create=true,reset=true,arm=true,complete=true,remove=false;
    unsigned wake=WAIT_OBJECT_0,createCount=0,closeCount=0,armCount=0;
    UINT64 setupNs=0;
    std::vector<unsigned> grants;
} eventApi;
struct Fence {
    UINT64 signaled=0,completed=0;unsigned reads=0;
    bool finishAfterRead=false;
    UINT64 GetCompletedValue(){++reads;const auto frozen=completed;if(finishAfterRead)completed=signaled;return frozen;}
    int SetEventOnCompletion(UINT64 target,HANDLE handle){
        if(!handle || target!=signaled)throw std::runtime_error("nonexistent event or unsignalled producer");
        if(handle->fence && handle->fence->completed<handle->target)
            throw std::runtime_error("second pending registration on reused event");
        NC::now+=eventApi.setupNs;
        ++eventApi.armCount;
        if(!eventApi.arm)return -1;
        handle->target=target;handle->fence=this;return 0;
    }
};
HANDLE CreateEventW(void*,bool,bool,const wchar_t*){
    ++eventApi.createCount;return eventApi.create?new TestEvent{}:nullptr;
}
bool ResetEvent(HANDLE handle){
    if(!handle)throw std::runtime_error("reset missing event");
    if(!eventApi.reset)return false;
    handle->signaled=false;return true;
}
void CloseHandle(HANDLE handle){++eventApi.closeCount;delete handle;}
unsigned WaitForSingleObject(HANDLE handle,unsigned ms){
    if(!handle || !handle->fence || ms==UINT_MAX)throw std::runtime_error("unbounded or unarmed wait");
    if(!ms)return handle->signaled?WAIT_OBJECT_0:WAIT_TIMEOUT;
    eventApi.grants.push_back(ms);NC::now+=ms*1000000ull;
    if(eventApi.remove)handle->fence->completed=UINT64_MAX;
    else if(eventApi.complete)handle->fence->completed=handle->target;
    handle->signaled=eventApi.wake==WAIT_OBJECT_0;
    return eventApi.wake;
}
namespace FrameLifecycle::Dx12 {
struct ModeledUses {ID3D12Resource* busy=nullptr;bool CanReuse(ID3D12Resource* r)const{return r!=busy;}};
inline ModeledUses& Uses(){static ModeledUses uses;return uses;}
}
struct Queue {
    unsigned refs=1;
    void AddRef(){++refs;}
    void Release(){if (refs<=1) throw std::logic_error("unexpected queue release"); --refs;}
    bool fail=false,throwExecute=false,failSnapshot=false,completeSnapshot=false;Fence* early=nullptr;
    unsigned executes=0,signals=0,gpuWaits=0;
    Fence* cutFence=nullptr;bool completeCut=true;unsigned prefixSignals=0;
    std::vector<char> order;Command* prefixList=nullptr;
    std::uint64_t prefixCpuNs=0;
    bool failGpuWait=false;Fence* waitedFence=nullptr;UINT64 waitedValue=0;
    int Wait(Fence* producer,UINT64 required) {
        ++gpuWaits;waitedFence=producer;waitedValue=required;return failGpuWait?-1:0;
    }
    Fence* lastSignalFence=nullptr;UINT64 lastSignalValue=0;
    int Signal(Fence* fence,UINT64 value){++signals;lastSignalFence=fence;lastSignalValue=value;if(fail || (early==fence && failSnapshot))return -1;fence->signaled=value;if(early==fence && completeSnapshot)fence->completed=value;
        if(cutFence==fence){order.push_back('S');++prefixSignals;if(completeCut)fence->completed=value;}
        else if(cutFence && fence!=early)order.push_back('F');return 0;}
    void ExecuteCommandLists(UINT,Command** work){
#ifndef FIXTURE_DETERMINISTIC_HOST_TIMING
        const auto begin=std::chrono::steady_clock::now();
#endif
        if(cutFence)order.push_back(*work==prefixList?'P':'T');
        ++executes;if(throwExecute)throw std::runtime_error("Execute may have submitted before failing");
        if(cutFence && *work==prefixList){
#ifdef FIXTURE_DETERMINISTIC_HOST_TIMING
            // Test-only boundary clock: each modeled prefix takes one ns in both builds.
            ++prefixCpuNs;
#else
            prefixCpuNs+=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-begin).count();
#endif
        }
    }
};
// Observe the optional native-depth lease boundary, not its resource/fence policy.
// The extracted production sections must notify it before Execute and after Signal,
// including failed Signal and possibly submitted exceptions.
struct GuideSubmissionSpy {
    Queue* queue=nullptr;unsigned begins=0,finishes=0,discards=0,executeAtBegin=0,signalAtBegin=0;
    Fence* fence=nullptr;UINT64 value=0;int result=0;
    void BeforeSubmit(){
        if(!queue||begins!=finishes+discards)throw std::logic_error("duplicate guide lease submission");
        ++begins;executeAtBegin=queue->executes;signalAtBegin=queue->signals;
    }
    void DiscardUnsubmitted(){
        if(begins!=finishes+discards+1 || queue->executes!=executeAtBegin)
            throw std::logic_error("discarded a forwarded or unarmed guide lease");
        ++discards;
    }
    void FrameSignal(Fence* f,UINT64 v,int hr){
        if(!queue||begins!=finishes+discards+1||queue->executes<=executeAtBegin||queue->signals!=signalAtBegin+(queue->early?2:1)+(queue->cutFence?1:0)||
           queue->lastSignalFence!=f||queue->lastSignalValue!=v||hr!=(queue->fail?-1:0))
            throw std::logic_error("guide lease signal identity or ordering changed");
        ++finishes;fence=f;value=v;result=hr;
    }
};
using ID3D12Fence=Fence;using ID3D12CommandQueue=Queue;
namespace DlssNr::Backend {
struct DanielNrBackend {
    unsigned submitting=0,submitted=0,discards=0;
    DanielNrBackend(Device*,Queue*,const std::string&) {}
    bool Shutdown() {return true;}
    bool Rebind(Queue*) {return true;}
    void InvalidateHistory() {}
    void Submitting(Queue*,UINT,Command**) {++submitting;}
    void Submitted(Queue*,UINT,Command**) {++submitted;}
    void SubmissionDeclined(Command*){}
    NrFrameReceipt LastReceipt(){return {};}
    void DiscardRecorded(Command*) {++discards;}
    const char* Status() const {return "test public transport";}
};
}
namespace DanielRuntime::Gpu {
bool refuseOwned=false;
unsigned ownedAttempts=0;
bool ExecuteOwned(Queue* q,UINT count,Command** lists) {
    ++ownedAttempts;
    if(refuseOwned)return false;
    q->ExecuteCommandLists(count,lists);return true;
}
}
namespace AmdPresentExperimental {struct Backend;}
namespace DlssNr::Backend {using LmxxfBackend=AmdPresentExperimental::Backend;}
void Check(int value){if(value<0)throw std::runtime_error("Signal failed");}
void OptiFfxOpticalflowContextDestroy(int*){}
#define LOG_WARN(...) do{}while(false)
template<class T> struct Option {T value;T value_or_default()const{return value;}};
struct Config {
    Option<int> LegacyFlowEngine{1},NrPresentWaitCapMs{100},F5AutoFfxPercent{0};
    Option<bool> LegacyFlowCamera{true},LegacyFlowEdges{true},LegacyFlowStillHud{true},LegacyFlowBackground{true};
    Option<bool> FGXeFGDepthInverted{false},NrExposureGuard{false};
    static Config* Instance(){static Config config;return &config;}
};
namespace AmdPresentExperimental {
enum class GuideExportResult { Unobserved, Ready, MissingTextures, MotionRejected, PostRejected, ResourceMismatch };
inline const char* GuideExportName(GuideExportResult result) {
    switch(result) {
    case GuideExportResult::Ready: return "ready";
    case GuideExportResult::MissingTextures: return "missing-textures";
    case GuideExportResult::MotionRejected: return "motion-rejected";
    case GuideExportResult::PostRejected: return "post-rejected";
    case GuideExportResult::ResourceMismatch: return "resource-mismatch";
    default: return "unobserved";
    }
}
struct GuideExportObservation {
    LegacyGuideSafety::FrameStamp frame{};
    FrameLifecycle::FrameIdentity estimateCurrent{};
    std::uint64_t observedTick=0;
    GuideExportResult result=GuideExportResult::Unobserved;
    FrameLifecycle::Rejection receiptStatus=FrameLifecycle::Rejection::IdentityMissing;
    bool mainChecked=false,postChecked=false;
    std::uint64_t completed=0,required=0,postCompleted=0,postRequired=0;
};
// Captured from the list that actually read/restored the original guides or
// wrote the scaled pair. The SDK-facing offer is validated against this record.
struct PostGuideSubmission {
    LegacyGuideSafety::FrameStamp frame{};
    std::uintptr_t queue=0,list=0,fence=0,motion=0,depth=0;
    std::uint64_t serial=0;
    bool native=false;
};
using GuideSafetySnapshot=LegacyGuideSafety::Snapshot;
inline GuideSafetySnapshot guideSafetyReport{};
unsigned created=0,destroyed=0;
struct F5LegacyFlow {
    struct Settings {bool camera=true,edges=true,stillHud=true,background=true,transientGuard=false,exposureGuard=false;};
    LegacyGuideSafety::Gate gate;LegacyGuideSafety::Sample sample;
    LegacyGuideSafety::FrameStamp observed{};
    Fence* submittedFence=nullptr;Queue* submittedQueue=nullptr;Command* submittedList=nullptr;UINT64 target=0;
    bool valid=true,unsafe=false,cut=false,unknown=false,cutUnread=false,pending=false,registered=false;
    unsigned resets=0,submissions=0,recordCalls=0,unreliablePercent=0;
    bool skipPublish=false,safetyReady_=true,currentMeasurement_=true,failed_=false;
    bool& valid_=valid;
    LegacyGuideSafety::FrameStamp& currentFrame_=observed;
    LegacyGuideSafety::Gate& safety_=gate;
    void PollSafety(const LegacyGuideSafety::Completion* observed=nullptr){Poll(observed);}
    F5LegacyFlow(){++created;}~F5LegacyFlow(){++destroyed;}
    bool TransientGuardAvailable()const{return true;}
    bool ReadCurrentCut(const LegacyGuideSafety::FrameStamp& frame,bool& value){
        if(!LegacyGuideSafety::SameFrame(sample.frame,frame))return false;value=sample.sceneCut;return true;
    }
    bool CurrentSceneCut(const LegacyGuideSafety::FrameStamp& frame,const LegacyGuideSafety::Completion* observed=nullptr){Poll(observed);return sample.sceneCut&&sample.frame.serial==frame.serial&&LegacyGuideSafety::SameSource(sample.frame,frame);}
    bool Init(Device*){return true;}bool Failed()const{return false;}std::string Error()const{return {};}
    bool HasUnsubmittedRecording()const{return pending&&!registered;}
    void Reset(){++resets;gate.Reset();pending=registered=cutUnread=false;}
    bool Record(Command*,ID3D12Resource*,int,ID3D12Resource*,bool,ID3D12Resource* destination,UINT width,UINT height,
                const Settings&,const LegacyGuideSafety::FrameStamp& frame={},Command* =nullptr){
        ++recordCalls;
        if(destination) destination->recordedSource=frame.source.identity;
        observed=frame;sample={};sample.frame=frame;sample.flowValid=valid;sample.sceneCut=cut;
        sample.counters.pixels=width*height;
        sample.counters.weakEvidence=sample.counters.rejected=sample.counters.unreliable=
            sample.counters.pixels*unreliablePercent/100;
        if(unsafe)sample.counters.weakEvidence=sample.counters.rejected=sample.counters.unreliable=sample.counters.pixels/2;
        pending=true;registered=false;return valid;
    }
    bool Submitted(Queue* queue,Command* list,Fence* fence,UINT64 value){
        if(!pending||!fence||fence->signaled<value||value!=sample.frame.serial)return false;
        submittedFence=fence;submittedQueue=queue;submittedList=list;target=value;registered=true;++submissions;return true;
    }
    void Poll(const LegacyGuideSafety::Completion* observed=nullptr){
        if(!pending||!registered)return;
        if(observed && observed->fence!=reinterpret_cast<uintptr_t>(submittedFence))return;
        const auto completed=observed?observed->value:submittedFence->completed;
        if(completed<target)return;
        const auto identity=reinterpret_cast<std::uintptr_t>(submittedFence);
        if(unknown)gate.Reset();else if(!skipPublish)gate.Publish(sample,{identity,target,reinterpret_cast<std::uintptr_t>(submittedQueue),
            reinterpret_cast<std::uintptr_t>(submittedList)},{identity,completed});
        pending=false;cutUnread=sample.sceneCut;
    }
    bool ReadSceneCut(bool consume=true){Poll();bool found=cutUnread;if(consume)cutUnread=false;return found;}
    LegacyGuideSafety::Decision Safety(const LegacyGuideSafety::FrameStamp& current,const LegacyGuideSafety::Completion* observed) {
    PollSafety(observed);
    auto result=safety_.Evaluate(current,valid_ && !failed_);
    if(!LegacyGuideSafety::SameFrame(current,currentFrame_)){
        result.eligible=result.fgUsable=false;result.resetHistory=result.continuityReset=true;result.reason=LegacyGuideSafety::Reason::SourceChanged;
    }else if(!safetyReady_ || !currentMeasurement_ ||
             (observed && (!observed->fence || (result.sampleSubmission.fence &&
                           (result.sampleSubmission.fence!=observed->fence || !observed->Reached(result.sampleSubmission.value))) ||
                           (result.reason==LegacyGuideSafety::Reason::Unknown && !observed->Reached(current.serial))))) {
        result.eligible=result.fgUsable=false;result.resetHistory=result.continuityReset=false;result.reason=LegacyGuideSafety::Reason::Pending;
    }
    return result;
}
};
struct Backend {
    struct GuideBoundary{void Submitting(unsigned,Command* const*){}void Submitted(Queue*,unsigned,Command* const*){}};GuideBoundary* guides=nullptr;
    unsigned invalidations=0;void InvalidateHistory(){++invalidations;}
    bool enqueueAccepted=true;
    bool Lmxxf() const {return false;}
    std::atomic<bool> idleUntracked {false};
    // References cover real D3D12 submissions even if EnqueueHip fails before Follow.
    std::array<ID3D12CommandQueue*, 8> idleQueues{};
    unsigned idleQueueCount = 0;
void TrackIdleQueue(ID3D12CommandQueue* q) {
    if (!api || Lmxxf()) return;
    for (unsigned i = 0; i < idleQueueCount; ++i) if (idleQueues[i] == q) return;
    if (!q || idleQueueCount == idleQueues.size()) { idleUntracked = true; return; }
    q->AddRef();
    idleQueues[idleQueueCount++] = q;
}
void ClearIdleQueues() {
    while (idleQueueCount) idleQueues[--idleQueueCount]->Release();
}
    ~Backend(){ClearIdleQueues();}
    std::mutex jobMutex;void* session=(void*)1;
    struct {void* job=(void*)2;Command* cmd=nullptr;LmvEvidence::Correlation evidence{};} pendingJobInfo;
    std::atomic<Command*> pendingList{nullptr};
    static inline Backend* active=nullptr;
    static int Enqueue(void*,void*,Queue*){return active->enqueueAccepted?0:-1;}
    static int Retire(void*,void*){return 0;}static int Cancel(void*,void*){return 0;}
    static uint32_t Features(){return MOCHIZUKI_NR_FEATURE_OBSERVED_WORK;}
    static int Info(void*,MochizukiNrInfo* info){info->struct_size=sizeof *info;return 0;}
    struct Api {decltype(&Features) getFeatures=Features;decltype(&Info) getInfo=Info;
      struct {decltype(&Enqueue) EnqueueHip=Enqueue;decltype(&Backend::Retire) Retire=Backend::Retire;decltype(&Cancel) CancelUnsubmitted=Cancel;int(*GetLastError)(char*,uint32_t)=nullptr;}table;} storage;
    Api* api=&storage;
    struct Capture{void Fail(const char*){}bool Active(){return false;}template<class F>void Attempt(F f){f();}void Submitted(Queue*,MochizukiNrInfo&,bool){}};Capture* capture=nullptr;
    Backend(){active=this;}void SetStatus(const char*){} const char* Status(){return "sdk";}
    void InvalidateFastInfo(unsigned){}
    bool ReadMochizukiInfo(MochizukiNrInfo&){return false;}
using BeforeOwnConsumer = void (*)(void*,ID3D12CommandList*,const MochizukiNrInfo*) noexcept;
struct OwnSubmission { bool producerExecuted=false, consumerExecuted=false, producerSignaled=false; };
using FinishOwnConsumer = std::function<bool(const MochizukiNrInfo*)>;
bool SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                        BeforeOwnConsumer beforeConsumer=nullptr,void* consumerContext=nullptr,
                        const FinishOwnConsumer& finishConsumer={},OwnSubmission* outcome=nullptr,
                        ID3D12Fence* producerFence=nullptr,std::uint64_t producerValue=0);
};
bool Backend::SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                                BeforeOwnConsumer beforeConsumer,void* consumerContext,
                                const FinishOwnConsumer& finishConsumer,OwnSubmission* outcome,
                                ID3D12Fence* producerFence,std::uint64_t producerValue)
{
    if(outcome)*outcome={};
    const auto lock = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrSubmitLock,
        [&] { return std::lock_guard(jobMutex); });
    LmvEvidence::Context jobEvidence(pendingJobInfo.job?pendingJobInfo.evidence:LmvEvidence::Correlation{});
    if (!q || !producer || !consumer ||
        (pendingJobInfo.job && (!session || !api || !api->table.EnqueueHip || !api->table.Retire)))
    {
        // Nothing has reached a queue: cancel the unsubmitted job instead of
        // leaving it pending forever or trying to retire GPU work that never ran.
        if (pendingJobInfo.job && session && api && api->table.CancelUnsubmitted)
            LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job));
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        if(capture)capture->Fail("NR gönderimi başarısız; karşılaştırma kaydı iptal edildi.");
        SetStatus("lmxxf: own-list submission has invalid queue, lists or pending session");
        return false;
    }
    if (pendingJobInfo.job) TrackIdleQueue(q);
    bool enqueueAccepted = false;
    // Retire must run even when recording/closing the deferred consumer throws
    // after the producer or Vulkan work has escaped. Runtime Retire preserves its
    // own queue completion obligations; the host quarantines its affected lists.
    const auto retire = [&] {
        if (pendingJobInfo.job) Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrRetire,
            [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiRetire, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.Retire(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job)); });
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
    };
    try {
        if (guides) guides->Submitting(1, &producer);
        Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::QueueExecute,
            [&] { LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{q->ExecuteCommandLists(1, &producer);}); });
        const bool signaled=producerFence && producerValue && producerValue!=UINT64_MAX &&
            SUCCEEDED(Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::GuideSignal,
                [&] { return LmvEvidence::Signal(LmvEvidence::Site::MochiProducerSignal,q,producerFence,producerValue); }));
        if(outcome)outcome->producerSignaled=signaled;
        if (guides) guides->Submitted(q, 1, &producer);
        if(outcome)outcome->producerExecuted=true;
        if (pendingJobInfo.job)
        {
            enqueueAccepted = Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::NrEnqueue,
                [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiEnqueue, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.EnqueueHip(session, pendingJobInfo.job, q); }, LmvEvidence::Object(pendingJobInfo.job)); }) == LMXXF_NR_OK;
            if (!enqueueAccepted)
            {
                InvalidateFastInfo(MOCHIZUKI_NR_FAST_RECORD_FAILED);
                char err[256] {};
                if (api->table.GetLastError) api->table.GetLastError(err, sizeof err);
                SetStatus((std::string("lmxxf: EnqueueHip failed: ") + err).c_str());
            }
        }
        MochizukiNrInfo proof{};proof.struct_size=sizeof proof;
        const bool observed=enqueueAccepted&&api&&api->getFeatures&&
            (api->getFeatures()&MOCHIZUKI_NR_FEATURE_OBSERVED_WORK)&&api->getInfo&&session&&
            Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::NrInfo,
                [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiGetInfo, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->getInfo(session,&proof); }); })==LMXXF_NR_OK&&proof.struct_size>=MOCHIZUKI_NR_INFO_COLOUR_BYTES&&
            !proof.building&&!proof.failed;
        if(enqueueAccepted&&!observed)SetStatus("mochizuki: observed model work unsupported/unknown; original frame retained");
        const bool acceptedWork=finishConsumer ? Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrFinishConsumer,
            Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::ConsumerFinalize,
            [&] { return finishConsumer(observed?&proof:nullptr); }) :
            observed&&proof.fast_real_passes>0;
        if(beforeConsumer)beforeConsumer(consumerContext,consumer,observed?&proof:nullptr);
        Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrConsumerExecute,
            [&] { LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{q->ExecuteCommandLists(1, &consumer);}); });
        if(outcome)outcome->consumerExecuted=true;
        if(capture && capture->Active())capture->Attempt([&]{
            // Submitted signals its output-copy fence even when acceptance is
            // false. Never turn a legacy planned counter into capture evidence.
            capture->Submitted(q,proof,observed&&acceptedWork);
        });
    } catch (...) {
        idleUntracked = true;
        if(capture)capture->Fail("NR tüketici kaydı başarısız; uçuş halindeki kaynaklar korunuyor.");
        retire();
        throw;
    }
    retire();
    return enqueueAccepted;
}
struct Stabilizer {void Invalidate(){}};
struct Detail {unsigned discards=0;void DiscardUnsubmitted(Command*){++discards;}void InvalidateReference(){} bool SubmissionPossible(Queue*,Command*){return true;}bool Submitted(Queue*,Command*,UINT64,bool){return true;}};
// FSR/D3D boundary double: preserve distinct resampled resources and observe final submission proof.
namespace LegacyFsr {struct Stage {
    ID3D12Resource fullMotion,fullDepth;unsigned finishes=0;bool submitted=false;
    void Finish(bool proof){++finishes;submitted=proof;}
    ID3D12Resource* FullMotion(){return &fullMotion;}
    ID3D12Resource* FullDepth(){return &fullDepth;}
};}
#define HAS_F5_PREPARATION
namespace DeterministicF5 {
inline unsigned GetLastError(){return 0;}
using ID3D12Device = Device;
using HMODULE = void*;
using LPCWSTR = const wchar_t*;
using DWORD = unsigned;
#ifndef WINAPI
#define WINAPI
#endif
constexpr unsigned GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4;
inline bool GetModuleHandleExW(unsigned, LPCWSTR, HMODULE* h){ *h=reinterpret_cast<void*>(1); return true; }
inline void FreeLibrary(HMODULE){}
inline void FreeLibraryAndExitThread(HMODULE,DWORD){}
inline void CloseHandle(void*){}
inline void* CreateThread(void*,unsigned,DWORD(WINAPI *run)(void*),void* argument,unsigned,void*){
    run(argument);
    return reinterpret_cast<void*>(2);
}
template<class T> struct ComPtr {
    T* value=nullptr;
    ComPtr& operator=(T* p){value=p;return *this;}
    T* Get()const{return value;}
};
class F5Preparation {
public:
    enum class State { Idle, Pending, Ready, Failed };
    F5Preparation();
    ~F5Preparation();
    F5Preparation(const F5Preparation&) = delete;
    F5Preparation& operator=(const F5Preparation&) = delete;
    State PollOrStart(ID3D12Device*, std::unique_ptr<F5LegacyFlow>& active, LmvEvidence::Correlation key = {});
    void Invalidate();
    void RetryFailed();
    std::string_view Error() const noexcept;
private:
    struct Ticket;
    enum class StartError { None, Allocation, Module, Thread };
    std::shared_ptr<Ticket> ticket_;
    ID3D12Device* device_ = nullptr; // Identity only. The ticket or active flow owns its device.
    StartError startError_ = StartError::None;
};
namespace {
std::atomic_bool f5InitInFlight{false};
}

struct F5Preparation::Ticket {
    LmvEvidence::Correlation key{};
    ComPtr<ID3D12Device> device;
    std::unique_ptr<F5LegacyFlow> candidate;
    std::string error{"F5 initialization threw an exception"};
    std::atomic<State> state{State::Pending};

    struct Job {
        std::shared_ptr<Ticket> ticket;
        HMODULE module = nullptr;
    };
    static DWORD WINAPI Worker(void* argument) {
        HMODULE module;
        {
            const std::unique_ptr<Job> job(static_cast<Job*>(argument));
            module = job->module;
            auto& ticket = *job->ticket;
            LmvEvidence::Context context(ticket.key);
            LmvEvidence::Scope work(LmvEvidence::Site::F5Worker,LmvEvidence::EvidenceClass::ApplicationWork,ticket.key,
                                    LmvEvidence::Object(ticket.device.Get()));
            LmvEvidence::Milestone(LmvEvidence::Site::F5Worker,LmvEvidence::EventKind::Started);
            State result = State::Failed;
            try {
                auto flow = std::make_unique<F5LegacyFlow>();
                if (LmvEvidence::Boolean(LmvEvidence::Site::F5Init,[&]{return flow->Init(ticket.device.Get());})) {
                    ticket.candidate = std::move(flow);
                    result = State::Ready;
                } else {
                    ticket.error = flow->Error();
                }
            } catch (...) {
                // The fallback message was allocated before launch. Partial objects unwind here.
            }
            work.Returned(LmvEvidence::ResultDomain::Boolean,result==State::Ready,result==State::Ready);
            LmvEvidence::Milestone(LmvEvidence::Site::F5Worker,result==State::Ready?LmvEvidence::EventKind::Prepared:
                LmvEvidence::EventKind::Failure,{},result==State::Ready?LmvEvidence::Outcome::Returned:LmvEvidence::Outcome::Failed);
            ticket.state.store(result, std::memory_order_release);
        }
        // If the owner detached, its candidate and device have now been released.
        f5InitInFlight.store(false, std::memory_order_release);
        FreeLibraryAndExitThread(module, 0);
        return 0;
    }
};

F5Preparation::F5Preparation() = default;
F5Preparation::~F5Preparation() = default;

void F5Preparation::Invalidate() {
    ticket_.reset();
    startError_ = StartError::None;
}

void F5Preparation::RetryFailed() {
    if (startError_ != StartError::None ||
        (ticket_ && ticket_->state.load(std::memory_order_acquire) == State::Failed))
        Invalidate();
}

std::string_view F5Preparation::Error() const noexcept {
    switch (startError_) {
    case StartError::Allocation: return "F5 preparation allocation failed";
    case StartError::Module: return "F5 preparation module acquisition failed";
    case StartError::Thread: return "F5 preparation thread creation failed";
    default: break;
    }
    if (ticket_ && ticket_->state.load(std::memory_order_acquire) == State::Failed)
        return ticket_->error;
    return {};
}

F5Preparation::State F5Preparation::PollOrStart(ID3D12Device* device, std::unique_ptr<F5LegacyFlow>& active, LmvEvidence::Correlation key) {
    if (device_ != device) {
        Invalidate();
        active.reset();
        device_ = device;
    }
    if (!device) return State::Idle;
    if (active) return State::Ready;
    if (startError_ != StartError::None) return State::Failed;
    if (!ticket_) {
        bool expected = false;
        if (!f5InitInFlight.compare_exchange_strong(expected, true, std::memory_order_acq_rel))
            return State::Pending;

        std::unique_ptr<Ticket::Job> job;
        try {
            ticket_ = std::make_shared<Ticket>();
            ticket_->device = device;
            ticket_->key = key;
            job = std::make_unique<Ticket::Job>();
            job->ticket = ticket_;
        } catch (...) {
            LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(0),LmvEvidence::Outcome::Failed);
            startError_ = StartError::Allocation;
        }
        if (job) {
            if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                                   reinterpret_cast<LPCWSTR>(&Ticket::Worker), &job->module)) {
                // Transfer the argument before the new thread can dispose of it.
                auto* argument = job.release();
                if (auto thread = CreateThread(nullptr, 0, Ticket::Worker, argument, 0, nullptr)) {
                    LmvEvidence::Observe(LmvEvidence::Site::F5Worker,LmvEvidence::EventKind::Queued,key,LmvEvidence::Object(device));
                    CloseHandle(thread);
                } else {
                    const auto error=GetLastError();
                    LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(2),
                        LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
                    job.reset(argument);
                    FreeLibrary(job->module);
                    startError_ = StartError::Thread;
                }
            } else {
                const auto error=GetLastError();
                LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(1),
                    LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
                startError_ = StartError::Module;
            }
        }
        if (startError_ != StartError::None) {
            job.reset();
            ticket_.reset();
            f5InitInFlight.store(false, std::memory_order_release);
            return State::Failed;
        }
    }
    const auto result = ticket_->state.load(std::memory_order_acquire);
    if (result == State::Ready) {
        LmvEvidence::Observe(LmvEvidence::Site::F5Adopt,LmvEvidence::EventKind::Transition,ticket_->key,LmvEvidence::Object(device));
        active = std::move(ticket_->candidate);
        ticket_.reset();
    }
    return result;
}
}
using DeterministicF5::F5Preparation;
struct CutProbe {
    using HRESULT=int;
    Command copy;Fence completion;Ptr<Command> list_{&copy};Ptr<Fence> fence_{&completion};
    bool open_=false,signaled_=false;Queue* queue_=nullptr;HANDLE event_=nullptr;
    UINT64 registered_=0,ready_=0,late_=0;
    LegacyGuideSafety::FrameStamp frame_{};
    ~CutProbe(){if(event_)CloseHandle(event_);}
        HRESULT Submit(ID3D12CommandQueue* queue,const LegacyGuideSafety::FrameStamp& frame) {
        if(!queue || open_ || !list_ || !LegacyGuideSafety::Valid(frame))return E_FAIL;
        frame_=frame;queue_=queue;
        ID3D12CommandList* work[]={list_.Get()};
        queue->ExecuteCommandLists(1,work);
        const auto hr=queue->Signal(fence_.Get(),frame.serial);
        signaled_=SUCCEEDED(hr);return hr;
    }
    template<class Remaining> LegacyGuideSafety::Completion Observe(ID3D12CommandQueue* queue,const LegacyGuideSafety::FrameStamp& frame,Remaining remaining) {
        if(!signaled_ || queue!=queue_ || !LegacyGuideSafety::SameFrame(frame_,frame))return {};
        LegacyGuideSafety::Completion observation{reinterpret_cast<std::uintptr_t>(fence_.Get()),fence_->GetCompletedValue()};
        if(observation.value==UINT64_MAX || observation.Reached(frame.serial))return observation;
        if(!remaining())return observation;
        if(!event_)event_=CreateEventW(nullptr,TRUE,FALSE,nullptr);
        if(!event_)return observation;
        // Keep outstanding registrations alive after timeout. Reuse only after both
        // the previous signal and its event notification have actually arrived.
        if(registered_) {
            if(observation.value<registered_ || WaitForSingleObject(event_,0)!=WAIT_OBJECT_0)return observation;
            registered_=0;
        }
        if(!ResetEvent(event_) || FAILED(fence_->SetEventOnCompletion(frame.serial,event_)))return observation;
        registered_=frame.serial;
        const auto grant=remaining();
        if(grant) {
            WaitForSingleObject(event_,grant);
            observation.value=fence_->GetCompletedValue();
        }
        return observation;
    }
    bool Count(bool ready) {
        if(ready_+late_==600)ready_=late_=0;
        if(ready)++ready_;else ++late_;
        return ready_+late_==600;
    }
    std::uint64_t ReadyCount()const{return ready_;}
    std::uint64_t LateCount()const{return late_;}
};
struct Context {
    struct { GuideStage submitStage=GuideStage::Submission; } continuityGuard;
    AmdPreSr::DanielOutput::Continuity danielResidualHistory;
    std::unique_ptr<DlssNr::Backend::DanielNrBackend> danielSession;
    DlssNr::Backend::DanielNrBackend* daniel=nullptr;
    std::string danielDirectory;
    Ptr<Queue> danielQueue;
    uint64_t danielCookie=0;
    DlssNr::Backend::NrFrameReceipt publicReceipt{};
    bool failConsumer=false;
    std::atomic_bool guidesLeased=false;
    bool guideResizePending=false;
    Context()=default;
    Context(Device* d, Queue* q){device=d;queue=q;}
    void BeforeResize(){}
    // Live candidate retirement has its own harness; this fixture exercises
    // guide lease exclusion and submission ownership through the real Follow.
    void PollNrRetirement(){}
    bool Resume(){return true;}
    bool WaitForFrame(unsigned budget=0){
        if(!budget)return fenceStorage.completed>=serial;
        ++waits;fenceStorage.completed=fenceStorage.signaled;return true;
    }
    void TimedOut(const char*){}
    Device deviceStorage;Command commandStorage;ID3D12Resource resourceStorage,depthStorage;
    Fence fenceStorage;Queue queueStorage;
    Ptr<Device> device{&deviceStorage};Ptr<Command> cmd{&commandStorage};
    Ptr<Fence> fence{&fenceStorage};Ptr<Queue> queue{&queueStorage};
    Ptr<ID3D12Resource> input{&resourceStorage},motion{&resourceStorage},depth{&depthStorage};
    Ptr<ID3D12Resource> heldBack;
    Ptr<ID3D12Resource> flowInput,flowSparse,flowScd,flowScdReadback;
    std::unique_ptr<F5LegacyFlow> f5Flow;
    F5Preparation f5Preparation;
    F5Preparation::State lastF5Preparation=F5Preparation::State::Idle;
    int flowContext=0,format=28;bool flowCreated=false,flowFailed=false,flowRecordingPending=false,sceneReadbackPending=false;
    std::string_view loggedFlowProvider="none";
    UINT flowFrames=0,flowSignature=UINT_MAX,width=10,height=10;
    UINT postWidth=20,postHeight=20;LegacyFsr::Stage legacyFsr;
    bool postNativeGuides=false,guideLayoutKnown=false,lastNativeGuideLayout=false;
    UINT lastGuideWidth=0,lastGuideHeight=0,lastOutputWidth=0,lastOutputHeight=0;
    bool ObserveGuideLayout(bool native,UINT gw,UINT gh,UINT ow,UINT oh)
    {
        const bool changed=guideLayoutKnown && (native!=lastNativeGuideLayout || gw!=lastGuideWidth ||
            gh!=lastGuideHeight || ow!=lastOutputWidth || oh!=lastOutputHeight);
        guideLayoutKnown=true;lastNativeGuideLayout=native;lastGuideWidth=gw;lastGuideHeight=gh;
        lastOutputWidth=ow;lastOutputHeight=oh;
        return changed;
    }
    FlowContinuity flowContinuity;
    DlssNr::LegacyFrame::SourceHistory sourceHistory;
    DlssNr::LegacyFrame::SourceStamp guideSource{};
    std::uint64_t guideEpoch=1,serial=0;
    LegacyGuideSafety::FrameStamp lastGuideFrame{};
    LegacyGuideSafety::Decision lastGuideSafety{};
    bool guideResetPending=false,lastMfgEligible=false,lastUsesF5=false;
    Lemmylevni::F5Auto::State f5Auto{};
    bool F5Requested() {
        const auto* config=Config::Instance();
        const auto engine=config->LegacyFlowEngine.value_or_default();
        return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,
            static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),engine);
    }
    bool lastFlowValid=false,lastReset=false,stopped=false,pipelined=false,ffiCut=false,flowAvailable=true;
    struct {bool depthReversed=false;} heldNative;
    CutProbe cutPrefix;
    bool completePipelined=false,orderedFg=false;
    Ptr<ID3D12Resource> crossQueueMotion,crossQueueDepth;
    bool CanRecordNext(){
                if(crossQueueMotion) {
            auto& uses=FrameLifecycle::Dx12::Uses();
            if(guidesLeased.load() || !uses.CanReuse(crossQueueMotion.Get()) || !uses.CanReuse(crossQueueDepth.Get()))return false;
            crossQueueMotion.Reset();crossQueueDepth.Reset();
        }
        return true;
    }
    bool usingNative=false,postGuides=true,postSubmissionUnconfirmed=false;
    bool snapshotRecorded=false,requestSnapshots=false;Ptr<Fence> snapshotFence;
    bool cutDeadline=false;
    unsigned liveGuideBudget=0;
    UINT64 liveGuideStart=1;
    bool completionWaited=false;UINT64 completionWaitUs=0;
    void BeginGuideBudget(int chosenBudget,UINT64 frameStart){
        const bool guides=true;
        cutDeadline=orderedFg && F5Requested();
        struct {UINT64 cpuStartNs;} observation{frameStart};
                const int waitBudget=guides ? (chosenBudget<0?16:std::clamp(chosenBudget,0,16)) : chosenBudget;
        // 1.1.4 C1: NR-only shared Present deadline; 4000 restores the established wait path.
        const unsigned nrOnlyCap=static_cast<unsigned>(std::clamp(
            Config::Instance()->NrPresentWaitCapMs.value_or_default(),16,4000));
        const bool capNrOnly=!guides && chosenBudget<0 && nrOnlyCap<4000u;
        liveGuideBudget=guides?static_cast<unsigned>(waitBudget):0u;
        liveGuideStart=guides?observation.cpuStartNs:0;

    }
        unsigned RemainingGuideBudget() const {
        return MotionEvidence::RemainingMs(liveGuideBudget,liveGuideStart,NC::CpuNowNs(),cutDeadline);
    }
        struct SnapshotWaitEvent {
        HANDLE handle=nullptr;
        UINT64 registered=0;
        bool creationAttempted=false;
        ~SnapshotWaitEvent() { if(handle) CloseHandle(handle); }
    } snapshotWait;
    UINT64 ObserveSnapshotCompletion(UINT64 completed,bool& waited) {
        // Win32 accepts only whole milliseconds. Round down the time left before
        // the shared deadline, both before registering and immediately before waiting.
        const auto remainingWaitMs = [this]() -> unsigned {
            constexpr std::uint64_t nsPerMs = 1'000'000;
            const auto nowNs = NC::CpuNowNs();
            if(nowNs < liveGuideStart)return 0;
            const auto elapsedNs = nowNs - liveGuideStart;
            const auto budgetNs = liveGuideBudget * nsPerMs;
            if(elapsedNs >= budgetNs)return 0;
            return static_cast<unsigned>((budgetNs - elapsedNs) / nsPerMs);
        };
        if(completed==UINT64_MAX || completed>=serial || !remainingWaitMs())return completed;
        [[maybe_unused]] GuideProgress::PreserveLastError preserve;
        auto& event=snapshotWait;
        if(!event.creationAttempted){
            event.creationAttempted=true;
            event.handle=GuideProgress::Call(GuideDetail::SnapshotEventCreate, [&] {
                return CreateEventW(nullptr,TRUE,FALSE,nullptr);
            });
        }
        const bool reusable=event.handle && (!event.registered || (completed>=event.registered &&
            GuideProgress::Call(GuideDetail::SnapshotEventWait, [&] { return LmvEvidence::Wait(LmvEvidence::Site::SnapshotWait, LmvEvidence::Target(snapshotFence.Get(),event.registered), [&] { return WaitForSingleObject(event.handle,0); }, [] { return GetLastError(); }); })==WAIT_OBJECT_0));
        if(reusable && GuideProgress::Call(GuideDetail::SnapshotEventReset, [&] { return ResetEvent(event.handle); })){
            event.registered=0;
            if(SUCCEEDED(GuideProgress::Call(GuideDetail::SnapshotFenceArm, [&] {
                    return LmvEvidence::HResult(LmvEvidence::Site::FenceArm, [&] { return snapshotFence->SetEventOnCompletion(serial,event.handle); }, LmvEvidence::Target(snapshotFence.Get(),serial), LmvEvidence::EvidenceClass::GpuFence);
                }))){
                event.registered=serial;
                GuideProgress::Call(GuideDetail::SnapshotEventWait, [&] {
                    const auto remaining=remainingWaitMs();
                    if(!remaining)return;
                    waited=true;
                    const auto result=WaitForSingleObject(event.handle,remaining);
                    const auto error=result==WAIT_FAILED?GetLastError():0;
                    auto d=LmvEvidence::Target(snapshotFence.Get(),serial);
                    if(result==WAIT_FAILED){d.valid|=d.AuxiliaryError;d.auxiliaryError=error;}
                    LmvEvidence::Observe(LmvEvidence::Site::SnapshotWait,result==WAIT_FAILED?
                        LmvEvidence::EventKind::Failure:LmvEvidence::EventKind::Transition,
                        LmvEvidence::Current(),d,LmvEvidence::WaitOutcome(result),LmvEvidence::ResultDomain::Win32Wait,result);
                });
            }
        }
        // A wake, a failure and a timeout racing a real completion are all hints.
        return GuideProgress::Call(GuideDetail::GuideFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::SnapshotFence, LmvEvidence::Target(snapshotFence.Get(),serial), [&] { return snapshotFence->GetCompletedValue(); }); });
    }
    Command snapshotCommand;
        void CopyGuideSnapshot(ID3D12Resource* source,ID3D12Resource* snapshot) {
        Transition(cmd.Get(),source,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);
        Transition(cmd.Get(),snapshot,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(snapshot,source);
        Transition(cmd.Get(),snapshot,D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(),source,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    bool RecordGuideSnapshots(bool requested) {
        if(!requested || !snapshotMotion || !snapshotDepth)return false;
        GuideProgress::Scope progress(GuideDetail::GuideSnapshotCopy);
        CopyGuideSnapshot(motion.Get(),snapshotMotion.Get());
        CopyGuideSnapshot(depth.Get(),snapshotDepth.Get());
        return true;
    }
    Ptr<ID3D12Resource> snapshotMotion,snapshotDepth,lastExportedMotion,lastExportedDepth;
    MotionEvidence::Completion guideCompletion;PostGuideSubmission postGuideSubmission{};
    Ptr<Fence> postFence{&fenceStorage};Ptr<Command> postCmd{&commandStorage};uint64_t postSerial=0;
    void CopyNativeMotion(){if(!usingNative)throw std::runtime_error("unexpected native copy");}
    FrameLifecycle::FrameIdentity lastSubmittedIdentity{};
    FrameLifecycle::FrameIdentity CurrentFrameIdentity()const{return {71,frameToken.sequence,0,guideSource.generation,0};}
    GuideExportObservation lastGuideExport{};
    FrameLifecycle::MotionEstimate motionEstimate{};LegacyGuideSafety::FrameStamp previousGuideInput{};
    void ResetMotionData(){previousGuideInput={};motionEstimate={};}
        void PublishGuideEstimate(bool proven,ID3D12GraphicsCommandList* list,bool useF5,bool currentCutFlag) {
        GuideProgress::Scope progress(GuideDetail::GuideProof);
        using namespace FrameLifecycle;
        if(proven)lastSubmittedIdentity=lastGuideFrame.identity;
        const auto previous=previousGuideInput;
        previousGuideInput=proven?lastGuideFrame:LegacyGuideSafety::FrameStamp{};
        if(!proven || !lastFlowValid || !LegacyGuideSafety::SameSource(previous,lastGuideFrame) ||
           previous.serial+1!=lastGuideFrame.serial){
            lastMfgEligible=guideSafetyReport.mfgEligible=false;
            guideSafetyReport.producerStatus=proven?Rejection::FrameMismatch:Rejection::ProducerUnsubmitted;
            const auto key=LmvEvidence::Owner(LmvEvidence::Source(LmvEvidence::LocalFrame(lastGuideFrame.identity,LmvEvidence::Current()),
                lastGuideFrame.source.identity,lastGuideFrame.source.generation),lastGuideFrame.epoch);
            LmvEvidence::Details d{};d.valid=d.Detail;
            d.detail=static_cast<unsigned>(guideSafetyReport.producerStatus);
            if(previous.serial){d.valid|=d.Expected;d.expected=previous.serial+1;}
            if(lastGuideFrame.serial){d.valid|=d.Observed;d.observed=lastGuideFrame.serial;}
            const bool warming=proven && (!previous.serial || (LegacyGuideSafety::SameSource(previous,lastGuideFrame) && !lastFlowValid));
            LmvEvidence::Decision(LmvEvidence::Site::GuideProofDecision,key,d,
                warming?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed);
            return;
        }
        auto& e=motionEstimate;
        e.previous=previous.identity;e.current=lastGuideFrame.identity;
        e.source=usingNative?MotionSource::Native:useF5?MotionSource::F5:MotionSource::Ffx;
        e.sceneCut=currentCutFlag;
        auto& r=e.motion;
        r.identity=e.current;r.resource=reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotMotion.Get():motion.Get());
        r.producerQueue=reinterpret_cast<std::uintptr_t>(queue.Get());r.completionFence=reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotFence.Get():fence.Get());
        r.commandList=reinterpret_cast<std::uintptr_t>(list);r.completionValue=serial;r.resourceGeneration=guideEpoch;
        r.recordingGeneration=r.descriptorGeneration=serial;r.trackedState=r.expectedState=D3D12_RESOURCE_STATE_COMMON;
        r.lifetime=ResourceLifetime::Owned;r.stateKnown=r.submitted=true;r.nativeGameSource=usingNative;
        if(useF5 && (lastGuideSafety.currentFrame || lastGuideSafety.delayedUsable) && lastGuideSafety.counters.pixels) {
            const auto& s=lastGuideSafety;
            e.confidence={s.confidenceFrame,s.observedCompletion,
                static_cast<float>(s.counters.rejected)/s.counters.pixels,
                s.reason==LegacyGuideSafety::Reason::Ready || s.reason==LegacyGuideSafety::Reason::LowConfidence ||
                    s.reason==LegacyGuideSafety::Reason::Recovering,true};
            if(s.delayedUsable) {
                const auto& measured=s.sampleSubmission;
                e.confidence.sampleSerial=measured.value;e.confidence.producerQueue=measured.queue;
                e.confidence.completionFence=measured.fence;e.confidence.commandList=measured.list;
            }
        }
        guideSafetyReport.estimate=e;
        guideSafetyReport.producerStatus=MotionEvidence::Validate(e,lastGuideFrame.identity,r.producerQueue,
            guideCompletion.value,guideEpoch,serial,lastGuideSafety.delayedUsable);
        if(guideSafetyReport.producerStatus!=Rejection::None)lastMfgEligible=guideSafetyReport.mfgEligible=false;
    }
    bool lastBridgeReset=true;
    bool stableLast=false,frameSubmissionUnconfirmed=false,lastDepthReal=false,lastGuideDepthReversed=false;
    uint64_t sourceDetailGeneration=1;
    AmdPresentExperimental::ResidualContinuity residualHistory;
    Lemmylevni::FrameProvenance::Token frameToken{};
    LegacyGuideSafety::FrameStamp submittedGuideFrame{};xefg::SceneCutEvidence currentCut{};
    Detail* layers=nullptr;Detail* colourGuard=nullptr;
    Detail* sourceDetail=nullptr;
    std::unique_ptr<Stabilizer> stabilizer;
    unsigned waits=0;
    Backend backend;Backend* mochizuki=&backend;
    GuideSubmissionSpy guideLease;
    bool simulateFfxWarmup=false;
    bool RecordFlow(bool){
        const bool valid = flowFrames++ >= 6;
        return flowAvailable && (!simulateFfxWarmup || valid);
    }bool ReadSceneCut(bool=true,bool=false){return ffiCut;}
    void QueueSceneCut(){}
    void ReleaseBackBuffer(){++waits;fenceStorage.completed=fenceStorage.signaled;}
    struct GuideFrame {bool valid=false,reset=true,sceneCut=false,useF5=false,depthReversed=false;};
    void AdvanceSourceEpoch()
    {
        // Zero permanently disables new identity publication on impossible wrap.
        if (sourceDetailGeneration) ++sourceDetailGeneration;
        if (colourGuard) colourGuard->InvalidateReference();
    }
    void InvalidateNeuralHistory()
    {
        if (mochizuki) mochizuki->InvalidateHistory();
        if (daniel) daniel->InvalidateHistory();
    }
    void InvalidateResidualHistory()
    {
        residualHistory = {};
        danielResidualHistory = {};
        if (stabilizer) stabilizer->Invalidate();
    }
    void ResetGuideHistory(bool retainHistoryResources = false)
    {
        GuideProgress::Scope progress(GuideDetail::GuideHistoryReset);
        {
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            if (retainHistoryResources) {
                f5Preparation.RetryFailed();
                if (lastF5Preparation == F5Preparation::State::Failed)
                    lastF5Preparation = F5Preparation::State::Idle;
            } else {
                f5Preparation.Invalidate();
                lastF5Preparation = F5Preparation::State::Idle;
            }
        }
        ResetMotionData();
        const bool keepFlow = retainHistoryResources && flowCreated && !flowFailed && !flowRecordingPending;
        if (!keepFlow) {
            if (flowCreated) GuideProgress::Call(GuideDetail::FfxDestroy, [&] { return OptiFfxOpticalflowContextDestroy(&flowContext); });
            flowCreated = false;
            flowRecordingPending = false;
            flowInput.Reset();
            flowSparse.Reset();
            flowScd.Reset();
            flowScdReadback.Reset();
        }
        // The next FFX dispatch resets its luma/SCD histories in place. The SDK
        // still suppresses the first six dispatches; retaining PSOs is not proof
        // that a motion pair survived the missed source frame.
        flowFrames = 0;
        // This path already owns completion (or an unsubmitted recording).
        // Collect a completed first-failure packet before resetting its producer.
        // A same-source temporal gap needs fresh history, not fresh shaders/PSOs.
        // Failed initialization must still be destroyed so the next frame can retry.
        // Unsubmitted recordings advanced resource state tracking without execution;
        // temporal Reset cannot roll those states back, so rebuild after this fence.
        if (f5Flow) {
            GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->ReadSceneCut(false); });
            if (retainHistoryResources && !f5Flow->Failed() && !f5Flow->HasUnsubmittedRecording()) GuideProgress::Call(GuideDetail::F5Reset, [&] { return f5Flow->Reset(); });
            else GuideProgress::Call(GuideDetail::F5Destroy, [&] { return f5Flow.reset(); });
        }
        flowContinuity.Clear();
        flowSignature = UINT_MAX;
        sceneReadbackPending = false;
        lastDepthReal = false;
        InvalidateResidualHistory();
        guideSource={};++guideEpoch;lastGuideFrame={};lastGuideSafety={};
        guideResetPending=lastMfgEligible=lastUsesF5=lastFlowValid=false;
        if(guideSafetyReport.context==reinterpret_cast<std::uintptr_t>(this))guideSafetyReport={};
    }
    void FollowGuideSource(DlssNr::LegacyFrame::SourceStamp source)
    {
        // Called only after WaitForFrame and acceptance of this source's size/format.
        const bool sourceChanged = !source.identity || !source.generation || guideSource != source;
        if (sourceChanged) AdvanceSourceEpoch();
        if (guideResetPending || sourceChanged) ResetGuideHistory(!sourceChanged);
        guideSource=source;
    }
    void BypassSource(DlssNr::LegacyFrame::SourceStamp source,bool invalidateGuides=true)
    {
        const bool ownsGuides = source.identity && source.generation && source == guideSource;
        const bool ownsNeural = sourceHistory.Invalidate(source);
        if (ownsNeural) InvalidateNeuralHistory();
        if (ownsNeural || ownsGuides) InvalidateResidualHistory();
        if (invalidateGuides && ownsGuides)
        {
            if (!guideResetPending) AdvanceSourceEpoch();
            lastDepthReal = false;
            // This can run without a completed owner fence. Defer resource/history destruction until FollowGuideSource.
            guideResetPending=true;lastFlowValid=lastMfgEligible=false;lastGuideSafety={};
            if(guideSafetyReport.context==reinterpret_cast<std::uintptr_t>(this))
            {
                guideSafetyReport.safety={};guideSafetyReport.mfgEligible=false;guideSafetyReport.observedTick=0;
            }
        }
    }
    void UpdateGuideSafety(bool useF5,bool sceneCut,bool submissionProven=true,bool currentReadbackReady=true,
                           const LegacyGuideSafety::FrameStamp* previous=nullptr,
                           LegacyGuideSafety::Submission submitted=LegacyGuideSafety::Submission(),std::uint64_t completed=0,
                           const LegacyGuideSafety::Completion* observed=nullptr)
    {
        GuideProgress::Scope progress(GuideDetail::GuideSafety);
        lastUsesF5=useF5;
        lastGuideSafety=submissionProven && useF5 && f5Flow ? f5Flow->Safety(lastGuideFrame,observed) : LegacyGuideSafety::Decision{};
        if(lastGuideSafety.currentFrame && !currentReadbackReady) {
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;
            lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=false;
            lastGuideSafety.reason=LegacyGuideSafety::Reason::Pending;
        }
        lastGuideSafety.delayedUsable=submissionProven && useF5 && pipelined && !stopped && lastFlowValid && !sceneCut &&
            previous && LegacyGuideSafety::AcceptPrevious(lastGuideSafety,lastGuideFrame,*previous,submitted,completed);
        lastMfgEligible=submissionProven && !stopped && lastFlowValid &&
            (!useF5 || lastGuideSafety.delayedUsable ||
             (lastGuideSafety.currentFrame && lastGuideSafety.eligible && lastGuideSafety.fgUsable));
        if(!submissionProven || !lastFlowValid || stopped)
        {
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=true;
            lastGuideSafety.reason=!submissionProven || stopped ? LegacyGuideSafety::Reason::Unknown : LegacyGuideSafety::Reason::WarmingUp;
        }
        if(sceneCut)
        {
            lastMfgEligible=false;lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;
            lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=true;
            lastGuideSafety.reason=LegacyGuideSafety::Reason::SceneCut;
        }
        if(Lemmylevni::F5Auto::Observe(f5Auto,
               static_cast<std::uint32_t>(Config::Instance()->F5AutoFfxPercent.value_or_default()),
               Config::Instance()->LegacyFlowEngine.value_or_default(),
               useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut &&
                   lastGuideFrame.boundaryReason==FrameLifecycle::ResetReason::None,
               lastMfgEligible)) {
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5AutoFfx);
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            LOG_WARN("F5-AUTO-FFX: >= {}% of the last {} F5 decisions gave no MFG guides; FidelityFX optical flow is used until the option or the motion engine changes",
                     Config::Instance()->F5AutoFfxPercent.value_or_default(),Lemmylevni::F5Auto::Window);
        }
        using R=FrameLifecycle::ResetReason;
        using S=LegacyGuideSafety::Reason;
        auto& temporalReason=lastGuideSafety.temporalReason;
        if(lastGuideFrame.boundaryReason==R::DeviceRemoved)temporalReason=R::DeviceRemoved;
        else if(sceneCut || (useF5 && lastGuideSafety.reason==S::SceneCut))temporalReason=R::SceneCut;
        else if(lastGuideFrame.boundaryReason!=R::None)temporalReason=lastGuideFrame.boundaryReason;
        else if(!submissionProven || stopped || !lastFlowValid)temporalReason=R::ResourceInvalid;
        else if(useF5 && lastGuideSafety.reason==S::Pending && !lastBridgeReset)temporalReason=R::None;
        else if(lastBridgeReset || (useF5 && (lastGuideSafety.timelineChanged ||
                    (lastGuideSafety.reason!=S::LowConfidence && lastGuideSafety.continuityReset))))
            temporalReason=R::FrameIdentityDiscontinuity;
        else if(useF5 && (lastGuideSafety.reason==S::LowConfidence || lastGuideSafety.confidenceDegraded))
            temporalReason=R::LowMotionConfidence;
        else temporalReason=R::None;
        lastReset=lastBridgeReset=FrameLifecycle::TemporalController::ResetHistory(temporalReason);
        guideSafetyReport={reinterpret_cast<std::uintptr_t>(this),lastGuideFrame,lastGuideSafety,useF5,lastMfgEligible,
                           GetTickCount64()};
    }
    struct GuideRecordingGuard
    {
        Context& owner;
        bool mayBeSubmitted=false;
        ~GuideRecordingGuard(){if(!mayBeSubmitted){GuideProgress::Scope progress(GuideDetail::GuideRollback);owner.ResetGuideHistory();}}
    };
    GuideFrame PrepareCore(ID3D12Resource* realDepth,DlssNr::LegacyFrame::SourceStamp source){
        const bool neural=true;
        const bool cutRequested=
            orderedFg && !usingNative && F5Requested()
            ;
        Command* cutList=cutRequested?&cutPrefix.copy:nullptr;
        const auto config = Config::Instance();
        using Preparation = F5Preparation::State;
        const bool requestF5 = !usingNative && F5Requested();
        {
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            const auto previous = lastF5Preparation;
            if (requestF5)
                lastF5Preparation = f5Preparation.PollOrStart(device.Get(), f5Flow,
                    LmvEvidence::Source(LmvEvidence::LocalFrame(CurrentFrameIdentity(),LmvEvidence::Current()),source.identity,source.generation));
            else {
                f5Preparation.Invalidate();
                lastF5Preparation = Preparation::Idle;
            }
            if (lastF5Preparation != previous) {
                if (lastF5Preparation == Preparation::Failed) {
                    try {
                        LOG_WARN("F5 motion preparation: {}", f5Preparation.Error());
                    } catch (const std::bad_alloc&) {
                        // Optional reporting must not interrupt the effective provider.
                    }
                } else if (lastF5Preparation == Preparation::Ready)
                    LOG_INFO("NR-TRANSIENT-3 spatial cut guard available={}", f5Flow->TransientGuardAvailable());
                else if (lastF5Preparation == Preparation::Pending)
                    LOG_INFO("F5 motion preparation pending");
            }
        }
        const bool useF5 = lastF5Preparation == Preparation::Ready;
        const bool useFfx = !usingNative && !useF5 && (!requestF5 || (flowCreated && !flowFailed));
        const bool noProvider = !usingNative && !useF5 && !useFfx;
        const F5LegacyFlow::Settings flowSettings {
            config->LegacyFlowCamera.value_or_default(), config->LegacyFlowEdges.value_or_default(),
            config->LegacyFlowStillHud.value_or_default(), config->LegacyFlowBackground.value_or_default(), neural, config->NrExposureGuard.value_or_default() };
        // The existing no-upscaler route has no automatic depth-convention detection.
        // Respect its explicit FG setting. Synthetic depth is never passed to F5.
        const bool depthReversed = usingNative ? heldNative.depthReversed : config->FGXeFGDepthInverted.value_or_default();
        lastDepthReal = realDepth != nullptr;
        constexpr UINT noProviderBit=512u, nativeBit=256u, f5Bit=1u;
        constexpr UINT providerBits=noProviderBit | nativeBit | f5Bit;
        const UINT signature = (noProvider?noProviderBit:0u) | (usingNative?nativeBit:0u) | (useF5?f5Bit:0u) | (lastDepthReal ? 32u : 0u) | (depthReversed ? 64u : 0u) |
            (useF5 ? (flowSettings.camera ? 2u : 0u) | (flowSettings.edges ? 4u : 0u) |
                     (flowSettings.stillHud ? 8u : 0u) | (flowSettings.background ? 16u : 0u) | (flowSettings.exposureGuard ? 128u : 0u) : 0u);
        using Reset=FrameLifecycle::ResetReason;
        const auto identity=CurrentFrameIdentity();
        const std::string_view provider=usingNative ? "native" : useF5 ? "F5" : useFfx ? "FFX" : "none";
        if(loggedFlowProvider!=provider){
            GuideProgress::Scope transition(GuideDetail::FlowProviderTransition);
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            LOG_INFO("GUIDE-PROVIDER old={} new={} source={}/{} session={} render={} present={} swapchain={} viewport={}",
                     loggedFlowProvider,provider,source.identity,source.generation,identity.sessionGeneration,
                     identity.renderFrameId,identity.presentId,identity.swapchainGeneration,identity.viewportId);
            loggedFlowProvider=provider;
        }
        Reset boundary=Reset::None;
        if(lastSubmittedIdentity.Valid() && identity.Valid()) {
            if(lastSubmittedIdentity.sessionGeneration!=identity.sessionGeneration ||
               lastSubmittedIdentity.viewportId!=identity.viewportId ||
               lastSubmittedIdentity.renderFrameId>=identity.renderFrameId)boundary=Reset::FrameIdentityDiscontinuity;
            else if(lastSubmittedIdentity.swapchainGeneration!=identity.swapchainGeneration)boundary=Reset::SwapchainGenerationChanged;
        }
        if (signature != flowSignature) {
            if(boundary==Reset::None && flowSignature!=UINT_MAX) {
                const auto changed=flowSignature ^ signature;
                if(changed & providerBits) boundary=Reset::ProviderReinit;
                else if(changed & (2u|4u|8u|16u|64u|128u))boundary=Reset::UserRequest;
            }
            // WaitForFrame above has completed before any histories or descriptors are reused.
            // FFX matches color alone. Arrival, loss or inversion of depth changes
            // this frame's densification and downstream history, but not the
            // consecutive color pair or its pending scene-cut measurement.
            if (!useFfx || (flowSignature & providerBits) != 0) {
                if (f5Flow) GuideProgress::Call(GuideDetail::F5Reset, [&] { return f5Flow->Reset(); });
                flowFrames = 0;
                sceneReadbackPending = false;
            }
            flowSignature = signature;
            ++guideEpoch;
        }
        lastGuideFrame={source,guideEpoch,serial+1,width,height,identity,boundary};
        bool flowValid = false, sceneCut = false;
        if(usingNative) {
            CopyNativeMotion();
            flowValid=true;
        } else if (useF5) {
            sceneCut = GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->ReadSceneCut(); });
            flowValid = GuideProgress::Call(GuideDetail::F5Record, [&] { return f5Flow->Record(cmd.Get(), input.Get(), format, lastDepthReal ? depth.Get() : nullptr,
                                        depthReversed, motion.Get(), width, height, flowSettings,lastGuideFrame,cutList); });
        } else if (useFfx) {
            flowValid = RecordFlow(lastDepthReal);
            sceneCut = ReadSceneCut();
            QueueSceneCut();
        }
        const bool guideReset = flowContinuity.Update(signature, flowValid, false);
        return {flowValid, guideReset, sceneCut, useF5, depthReversed};
    
    }
    bool Step(DlssNr::LegacyFrame::SourceStamp source={71,3},bool pipe=false,bool provider=false){
        guideLease.queue=queue.Get();auto* lease=&guideLease;
        frameToken=Lemmylevni::FrameProvenance::Published.Begin(reinterpret_cast<std::uintptr_t>(this),source.identity,source.generation,GetTickCount64());
        submittedGuideFrame={};motionEstimate={};guideCompletion={};
        struct HistoryGuard { Context& owner; DlssNr::LegacyFrame::SourceStamp source; bool kept=false,guideSubmitted=false;
            ~HistoryGuard(){GuideProgress::Scope progress(GuideDetail::FrameFinalization);if(!kept)owner.BypassSource(source,!guideSubmitted || owner.stopped);} } historyGuard{*this,source};
        struct FsrFinish{LegacyFsr::Stage& s;bool done=false;~FsrFinish(){if(!done)s.Finish(false);}} fsrFinish{legacyFsr};
        // Models only the owner's pre-existing WaitForFrame boundary; no new wait is hidden here.
        fenceStorage.completed=serial;
        lastFlowValid=lastMfgEligible=false;lastGuideSafety={};
        FollowGuideSource(source);pipelined=pipe;
        const auto prepared=PrepareCore(nullptr,source);
        lastFlowValid=prepared.valid;lastReset=lastBridgeReset=prepared.reset;
        const bool useF5=prepared.useF5;
        const bool submitCut=orderedFg && useF5;
        queue->cutFence=submitCut?&cutPrefix.completion:nullptr;queue->prefixList=&cutPrefix.copy;
        bool guides=true;const auto frameGrant=[&]{return pipe&&!completePipelined?0u:1u;};
        GuideRecordingGuard guideWork{*this};
        Ptr<Command> producer{provider ? &commandStorage : nullptr};
        if(requestSnapshots){
            cmd=&snapshotCommand;
            snapshotRecorded=RecordGuideSnapshots(provider && pipe && lastFlowValid);
            if(snapshotRecorded)producer=cmd;
            cmd=&commandStorage;
        }
        auto* back=&resourceStorage;Command* lists[]={&commandStorage};
        const bool measure=false;ID3D12Resource* result=nullptr;
        namespace Telemetry=Lemmylevni::Telemetry;Telemetry::ModelIdentity frameModel;
        struct {uint64_t submitUs=0,completionWaitUs=0,at=1,resultFrame=0,resultInputAt=0;bool resultKnown=false,completionWaited=false;NC::Outcome outcome=NC::Outcome::SubmittedUnknown;} observation;
        std::string observationDetail;bool neural=true,submissionInfoValid=false,modified=false,modelAdmitted=false;MochizukiNrInfo submissionInfo{};
        AmdPreSr::NrSourceDetail::FrameIdentity preparedIdentity{};bool consumerClosed=false;auto finishConsumer=[&](const MochizukiNrInfo*){
            if(failConsumer)throw std::runtime_error("unsubmitted consumer preparation failed");
            Check(cmd->Close());consumerClosed=true;return false;
        };
        bool publicOutputAdmitted=false;std::uintptr_t recordedDanielImage=0;
        struct{FrameLifecycle::FrameIdentity identity{};std::uint64_t nrEpoch=0;}neuralInput;
        AmdPreSr::DanielOutput::UnsubmittedRecording<DlssNr::Backend::DanielNrBackend,Command>
            danielRecording{daniel,cmd.Get()};
        if (!producer) {
            try { finishConsumer(nullptr); }
            catch (const std::exception& e) {
                if (!daniel) throw;
                // No native Execute has been reached. Preserve the original
                // frame and release only this unsubmitted recording's claims.
                // A genuinely invalid native list still follows the hard D3D
                // failure path: it cannot safely be reused on the next frame.
                if (!consumerClosed) Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateNeuralHistory();
                InvalidateResidualHistory();
                stableLast=false;
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail=e.what();
                return false;
            }
        }
        if (!pipelined || submitCut)
            heldBack = back;
        // The provider can throw after partial submission. Retain guide resources once work may have reached a queue.
        guideWork.mayBeSubmitted=true;
        // Refuse serial wrap before work can escape. Pending is set before the
        // provider call because it can throw after executing only its producer.
        if (frameSubmissionUnconfirmed || serial>=UINT64_MAX-1) Check(E_FAIL);
        frameSubmissionUnconfirmed=true;
        if(lease) lease->BeforeSubmit();
        bool neuralEnqueued=false,guideSubmissionProven=false,guideSignalSucceeded=false;
        const auto submitStart=NC::CpuNowNs();
        if(submitCut)Check(cutPrefix.Submit(queue.Get(),lastGuideFrame));
        if (producer)
        {
            DlssNr::Backend::LmxxfBackend::OwnSubmission submitted;
            neuralEnqueued=mochizuki->SubmitOwnLists(queue.Get(), producer.Get(), cmd.Get(),
                nullptr,nullptr,finishConsumer,&submitted,snapshotRecorded?snapshotFence.Get():nullptr,serial+1);
            guideSignalSucceeded=submitted.producerSignaled;
            guideSubmissionProven=submitted.producerExecuted && submitted.consumerExecuted;
        }
        else
        {
            if (daniel) daniel->Submitting(queue.Get(),1,lists);
            danielRecording.escaped=true; // Exceptions may follow a partial native submission.
            bool executed=true;
            if (daniel && publicReceipt.cookie) executed=GuideProgress::Call(GuideDetail::QueueExecute, [&] { return LmvEvidence::Boolean(LmvEvidence::Site::DanielPresentExecute,[&]{return DanielRuntime::Gpu::ExecuteOwned(queue.Get(),1,lists);},LmvEvidence::EvidenceClass::QueueSubmission); });
            else GuideProgress::Call(GuideDetail::QueueExecute, [&] { return queue->ExecuteCommandLists(1,lists); });
            if (!executed) {
                if(daniel)daniel->SubmissionDeclined(cmd.Get());
                danielRecording.escaped=false; // ExecuteOwned guarantees no forwarding on false.
                // The native tail may decline after our cut prefix reached the queue.
                // Cover that read before permitting any reset, allocator reuse or source replacement.
                if(submitCut) {
                    Check(queue->Signal(fence.Get(),++serial));
                    guideResetPending=true;
                }
                frameSubmissionUnconfirmed=false;
                guideWork.mayBeSubmitted=submitCut;
                if(!submitCut)heldBack.Reset();
                if(lease)lease->DiscardUnsubmitted();
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateResidualHistory();
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail="Daniel NR: native submission declined; current original retained";
                return false;
            }
            if (daniel) {
                daniel->Submitted(queue.Get(),1,lists);
                publicOutputAdmitted=publicOutputAdmitted && LmvEvidence::Eligible(LmvEvidence::Site::DanielPresentReceipt,LmvEvidence::ReceiptCheck::Submitted,
                    daniel->LastReceipt().SubmittedOutput(neuralInput.identity,neuralInput.nrEpoch,recordedDanielImage,
                        reinterpret_cast<std::uintptr_t>(cmd.Get()),reinterpret_cast<std::uintptr_t>(danielQueue.Get())));
            }
            guideSubmissionProven=true;
        }
        observation.submitUs=NC::ElapsedUs(submitStart);
        if (neural && daniel) {
            observation.outcome=publicOutputAdmitted&&modified ? NC::Outcome::SubmittedUnknown : NC::Outcome::SubmittedBypass;
            observationDetail=daniel->Status(); // Public output is not proof of model execution.
        }
        if (neural && producer) {
            if (!neuralEnqueued) {
                observation.outcome = NC::Outcome::SubmissionFailed;
                observationDetail = mochizuki->Status();
            } else {
                observation.outcome = NC::Outcome::SubmittedUnknown;
                if (submissionInfoValid && AdmittedModel(preparedIdentity,&submissionInfo,observation.at) && modified) {
                    observation.outcome=NC::Outcome::SubmittedReal;
                    observation.resultKnown=true;
                    observation.resultInputAt=observation.at;
                    observation.resultFrame=submissionInfo.fast_frame_id;
                } else if (submissionInfoValid && !submissionInfo.fast_real_passes)
                    observation.outcome=NC::Outcome::SubmittedBypass;
                if (!modified) observationDetail="original frame retained; model composition not admitted";
            }
        }
        bool neuralTimingAccepted=false;
        if (measure && result && neuralEnqueued && mochizuki)
        {
            // Enqueue publishes this job's actual pass count. Reading after Record would see the prepared
            // state (zero real passes). The owning Context mutex keeps Record -> Submit -> Read together.
            const auto& info=submissionInfo;
            if (submissionInfoValid &&
                info.struct_size>=offsetof(MochizukiNrInfo,failed)+sizeof(info.failed) && !info.failed)
            {
                neuralTimingAccepted=modelAdmitted;
                if (neuralTimingAccepted) frameModel=Telemetry::ModelIdentity::FromInfo(info);
            }
        }
        legacyFsr.Finish(guideSubmissionProven);fsrFinish.done=true;
        if (!guideSubmissionProven)
        {
            // Keep possibly used resources until the normal owner fence; discard their histories next frame.
            guideResetPending=true;lastFlowValid=lastMfgEligible=stableLast=false;lastGuideSafety={};
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
        }

        const auto frameSignal=Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrSignal, GuideDetail::FrameSignal,
            [&] { return LmvEvidence::Signal(LmvEvidence::Site::QueueSignal, queue.Get(), fence.Get(), ++serial); });
        continuityGuard.submitStage=FAILED(frameSignal) ? GuideStage::Signal : GuideStage::OwnershipHandoff;
        if(lease) lease->FrameSignal(fence.Get(),serial,frameSignal);
        // Admission=false can still execute the consumer. Its resources follow
        // the covering queue Signal regardless of the neural admission result.
        const bool detailSignaled=!sourceDetail || sourceDetail->Submitted(
            queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        const bool layersSignaled=!layers || layers->Submitted(queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        const bool colourSignaled=!colourGuard || colourGuard->Submitted(queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        if (FAILED(frameSignal)) observation.outcome = NC::Outcome::SubmissionFailed;
        Check(frameSignal);
        if (!detailSignaled || !layersSignaled || !colourSignaled) Check(E_FAIL);
        frameSubmissionUnconfirmed=false;
        Lemmylevni::FrameProvenance::Published.Submitted(frameToken,serial,
            observation.outcome==NC::Outcome::SubmittedReal,observation.resultFrame);
        auto* guideList=producer?producer.Get():cmd.Get();
        auto* guideFence=snapshotRecorded?snapshotFence.Get():fence.Get();
        bool motionSubmissionProven=guideSubmissionProven && (!snapshotRecorded || guideSignalSucceeded);
        if(guideSubmissionProven && useF5 && f5Flow) {
            // A failed early signal still leaves the F5 readbacks owned by the
            // real frame signal. Register that lifetime, but withhold this export.
            auto* readbackFence=motionSubmissionProven?guideFence:fence.Get();
            const bool registered=f5Flow->Submitted(queue.Get(),guideList,readbackFence,serial);
            motionSubmissionProven=motionSubmissionProven && registered;
        }
        if(guideSubmissionProven)flowRecordingPending=false;
        historyGuard.guideSubmitted=guideSubmissionProven;
        if(guideSubmissionProven && lastGuideFrame.serial==serial)submittedGuideFrame=lastGuideFrame;
        bool currentSceneCut=false;
        LegacyGuideSafety::DecisionFences f5Observed{};
        if (!pipelined || guides)
        {
            const auto completionWaitStart=NC::CpuNowNs();
            if(guides && !snapshotRecorded && !(orderedFg && useF5)) {
                if(Lemmylevni::Diagnostics::HostProgress::Call(
                    Lemmylevni::Diagnostics::HostProgress::Phase::NrFrameWait, GuideDetail::FrameCompletionWait,
                    [&] { return WaitForFrame(frameGrant()); }))heldBack.Reset();
            } else if(!pipelined)ReleaseBackBuffer();
            observation.completionWaited=!snapshotRecorded && !(orderedFg && useF5);
            if(!snapshotRecorded)observation.completionWaitUs=NC::ElapsedUs(completionWaitStart);
            // Read current cut evidence only from the completion used by export.
            // Leave it available for the next NR history decision.
            auto completed=GuideProgress::Call(GuideDetail::GuideFenceRead, [&] { return guideFence->GetCompletedValue(); });
            if(snapshotRecorded){
                if(motionSubmissionProven && !(orderedFg && useF5))
                    completed=ObserveSnapshotCompletion(completed,observation.completionWaited);
                observation.completionWaitUs=NC::ElapsedUs(completionWaitStart);
            }
            guideCompletion={lastGuideFrame.identity,reinterpret_cast<std::uintptr_t>(queue.Get()),
                reinterpret_cast<std::uintptr_t>(guideFence),reinterpret_cast<std::uintptr_t>(guideList),
                serial,guideEpoch,completed,reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotDepth.Get():depth.Get())};
            f5Observed.producer={guideCompletion.fence,guideCompletion.value};
            if (motionSubmissionProven && !stopped && f5Observed.producer.Reached(serial))
            {
                const bool freshCut = !usingNative && (useF5 ? GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->CurrentSceneCut(lastGuideFrame,&f5Observed.producer); }) : ReadSceneCut(false,true));
                currentSceneCut=freshCut;
                if(freshCut && LegacyGuideSafety::Valid(submittedGuideFrame) && submittedGuideFrame.serial==serial)
                    currentCut={submittedGuideFrame.source,submittedGuideFrame.epoch,submittedGuideFrame.serial};
            }
        }
        // An older completed sample retains its own identity and can authorize only an ordered FG read.
        bool currentCutReady=false;
        if(orderedFg && useF5 && motionSubmissionProven) {
            f5Observed.cut=submitCut ? cutPrefix.Observe(queue.Get(),lastGuideFrame,[&]{return RemainingGuideBudget();}) :
                f5Observed.producer;
            if(f5Observed.cut.Reached(serial))currentCutReady=f5Flow->ReadCurrentCut(lastGuideFrame,currentSceneCut);
            if(currentCutReady && currentSceneCut && LegacyGuideSafety::SameFrame(submittedGuideFrame,lastGuideFrame))
                currentCut={lastGuideFrame.source,lastGuideFrame.epoch,lastGuideFrame.serial};
            Lemmylevni::Measure::Count(currentCutReady?Lemmylevni::Measure::Counter::F5CutReady:Lemmylevni::Measure::Counter::F5CutLate);
            if(cutPrefix.Count(currentCutReady))
                LOG_INFO("F5 cut fence: ready={} late={} (late → kılavuz ihraç edilmedi)",
                         cutPrefix.ReadyCount(),cutPrefix.LateCount());
        }
        if(f5Observed.producer.value==UINT64_MAX || f5Observed.cut.value==UINT64_MAX)lastGuideFrame.boundaryReason=FrameLifecycle::ResetReason::DeviceRemoved;
        UpdateGuideSafety(useF5,currentSceneCut,motionSubmissionProven,
            !guides || (guideCompletion.value!=UINT64_MAX && guideCompletion.value>=serial),orderedFg && currentCutReady ? &previousGuideInput : nullptr,
            {guideCompletion.fence,guideCompletion.serial,guideCompletion.queue,guideCompletion.list},f5Observed.producer.value,&f5Observed.producer);
        if(orderedFg && useF5 && !currentCutReady) {
            lastMfgEligible=guideSafetyReport.mfgEligible=false;
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=lastGuideSafety.delayedUsable=false;
            if(lastGuideSafety.temporalReason==FrameLifecycle::ResetReason::None) {
                lastGuideSafety.reason=LegacyGuideSafety::Reason::Pending;
                lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=false;
            }
            guideSafetyReport.safety=lastGuideSafety;
        }
        PublishGuideEstimate(motionSubmissionProven,guideList,useF5,currentSceneCut);

        completionWaited=observation.completionWaited;completionWaitUs=observation.completionWaitUs;
        return true;
    }
    void RefuseNr(bool guideSubmitted){
        const auto source=guideSource;
        struct HistoryGuard { Context& owner; DlssNr::LegacyFrame::SourceStamp source; bool kept=false,guideSubmitted=false;
            ~HistoryGuard(){GuideProgress::Scope progress(GuideDetail::FrameFinalization);if(!kept)owner.BypassSource(source,!guideSubmitted || owner.stopped);} } historyGuard{*this,source};
#ifdef HAS_GUIDE_SUBMISSION_FLAG
        historyGuard.guideSubmitted=guideSubmitted;
#else
        (void)guideSubmitted;
#endif
    }
    bool AttemptSubmit(bool provider){
        const bool submitCut=false;
        guideLease.queue=queue.Get();auto* lease=&guideLease;
        struct FsrFinish{LegacyFsr::Stage& s;bool done=false;~FsrFinish(){if(!done)s.Finish(false);}} fsrFinish{legacyFsr};
        GuideRecordingGuard guideWork{*this};
        Ptr<Command> producer{provider ? &commandStorage : nullptr};
        auto* back=&resourceStorage;Command* lists[]={&commandStorage};
        const bool measure=false;ID3D12Resource* result=nullptr;
        namespace Telemetry=Lemmylevni::Telemetry;Telemetry::ModelIdentity frameModel;
        struct {uint64_t submitUs=0,completionWaitUs=0,at=1,resultFrame=0,resultInputAt=0;bool resultKnown=false,completionWaited=false;NC::Outcome outcome=NC::Outcome::SubmittedUnknown;} observation;
        std::string observationDetail;bool neural=true,submissionInfoValid=false,modified=false,modelAdmitted=false;MochizukiNrInfo submissionInfo{};
        AmdPreSr::NrSourceDetail::FrameIdentity preparedIdentity{};bool consumerClosed=false;auto finishConsumer=[&](const MochizukiNrInfo*){
            if(failConsumer)throw std::runtime_error("unsubmitted consumer preparation failed");
            Check(cmd->Close());consumerClosed=true;return false;
        };
        bool publicOutputAdmitted=false;std::uintptr_t recordedDanielImage=0;
        struct{FrameLifecycle::FrameIdentity identity{};std::uint64_t nrEpoch=0;}neuralInput;
        AmdPreSr::DanielOutput::UnsubmittedRecording<DlssNr::Backend::DanielNrBackend,Command>
            danielRecording{daniel,cmd.Get()};
        if (!producer) {
            try { finishConsumer(nullptr); }
            catch (const std::exception& e) {
                if (!daniel) throw;
                // No native Execute has been reached. Preserve the original
                // frame and release only this unsubmitted recording's claims.
                // A genuinely invalid native list still follows the hard D3D
                // failure path: it cannot safely be reused on the next frame.
                if (!consumerClosed) Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateNeuralHistory();
                InvalidateResidualHistory();
                stableLast=false;
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail=e.what();
                return false;
            }
        }
        if (!pipelined || submitCut)
            heldBack = back;
        // The provider can throw after partial submission. Retain guide resources once work may have reached a queue.
        guideWork.mayBeSubmitted=true;
        // Refuse serial wrap before work can escape. Pending is set before the
        // provider call because it can throw after executing only its producer.
        if (frameSubmissionUnconfirmed || serial>=UINT64_MAX-1) Check(E_FAIL);
        frameSubmissionUnconfirmed=true;
        if(lease) lease->BeforeSubmit();
        bool neuralEnqueued=false,guideSubmissionProven=false,guideSignalSucceeded=false;
        const auto submitStart=NC::CpuNowNs();
        if(submitCut)Check(cutPrefix.Submit(queue.Get(),lastGuideFrame));
        if (producer)
        {
            DlssNr::Backend::LmxxfBackend::OwnSubmission submitted;
            neuralEnqueued=mochizuki->SubmitOwnLists(queue.Get(), producer.Get(), cmd.Get(),
                nullptr,nullptr,finishConsumer,&submitted,snapshotRecorded?snapshotFence.Get():nullptr,serial+1);
            guideSignalSucceeded=submitted.producerSignaled;
            guideSubmissionProven=submitted.producerExecuted && submitted.consumerExecuted;
        }
        else
        {
            if (daniel) daniel->Submitting(queue.Get(),1,lists);
            danielRecording.escaped=true; // Exceptions may follow a partial native submission.
            bool executed=true;
            if (daniel && publicReceipt.cookie) executed=GuideProgress::Call(GuideDetail::QueueExecute, [&] { return LmvEvidence::Boolean(LmvEvidence::Site::DanielPresentExecute,[&]{return DanielRuntime::Gpu::ExecuteOwned(queue.Get(),1,lists);},LmvEvidence::EvidenceClass::QueueSubmission); });
            else GuideProgress::Call(GuideDetail::QueueExecute, [&] { return queue->ExecuteCommandLists(1,lists); });
            if (!executed) {
                if(daniel)daniel->SubmissionDeclined(cmd.Get());
                danielRecording.escaped=false; // ExecuteOwned guarantees no forwarding on false.
                // The native tail may decline after our cut prefix reached the queue.
                // Cover that read before permitting any reset, allocator reuse or source replacement.
                if(submitCut) {
                    Check(queue->Signal(fence.Get(),++serial));
                    guideResetPending=true;
                }
                frameSubmissionUnconfirmed=false;
                guideWork.mayBeSubmitted=submitCut;
                if(!submitCut)heldBack.Reset();
                if(lease)lease->DiscardUnsubmitted();
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateResidualHistory();
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail="Daniel NR: native submission declined; current original retained";
                return false;
            }
            if (daniel) {
                daniel->Submitted(queue.Get(),1,lists);
                publicOutputAdmitted=publicOutputAdmitted && LmvEvidence::Eligible(LmvEvidence::Site::DanielPresentReceipt,LmvEvidence::ReceiptCheck::Submitted,
                    daniel->LastReceipt().SubmittedOutput(neuralInput.identity,neuralInput.nrEpoch,recordedDanielImage,
                        reinterpret_cast<std::uintptr_t>(cmd.Get()),reinterpret_cast<std::uintptr_t>(danielQueue.Get())));
            }
            guideSubmissionProven=true;
        }
        observation.submitUs=NC::ElapsedUs(submitStart);
        if (neural && daniel) {
            observation.outcome=publicOutputAdmitted&&modified ? NC::Outcome::SubmittedUnknown : NC::Outcome::SubmittedBypass;
            observationDetail=daniel->Status(); // Public output is not proof of model execution.
        }
        if (neural && producer) {
            if (!neuralEnqueued) {
                observation.outcome = NC::Outcome::SubmissionFailed;
                observationDetail = mochizuki->Status();
            } else {
                observation.outcome = NC::Outcome::SubmittedUnknown;
                if (submissionInfoValid && AdmittedModel(preparedIdentity,&submissionInfo,observation.at) && modified) {
                    observation.outcome=NC::Outcome::SubmittedReal;
                    observation.resultKnown=true;
                    observation.resultInputAt=observation.at;
                    observation.resultFrame=submissionInfo.fast_frame_id;
                } else if (submissionInfoValid && !submissionInfo.fast_real_passes)
                    observation.outcome=NC::Outcome::SubmittedBypass;
                if (!modified) observationDetail="original frame retained; model composition not admitted";
            }
        }
        bool neuralTimingAccepted=false;
        if (measure && result && neuralEnqueued && mochizuki)
        {
            // Enqueue publishes this job's actual pass count. Reading after Record would see the prepared
            // state (zero real passes). The owning Context mutex keeps Record -> Submit -> Read together.
            const auto& info=submissionInfo;
            if (submissionInfoValid &&
                info.struct_size>=offsetof(MochizukiNrInfo,failed)+sizeof(info.failed) && !info.failed)
            {
                neuralTimingAccepted=modelAdmitted;
                if (neuralTimingAccepted) frameModel=Telemetry::ModelIdentity::FromInfo(info);
            }
        }
        legacyFsr.Finish(guideSubmissionProven);fsrFinish.done=true;
        if (!guideSubmissionProven)
        {
            // Keep possibly used resources until the normal owner fence; discard their histories next frame.
            guideResetPending=true;lastFlowValid=lastMfgEligible=stableLast=false;lastGuideSafety={};
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
        }

        return true;
    }
};
struct Guides
{
    GuideStage stage = GuideStage::NotRequested;
    bool preparedMotion=false,preparedDepth=false;
    DlssNr::LegacyFrame::SourceStamp attemptedSource{};
    Lemmylevni::FrameProvenance::Token provenance{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    xefg::SceneCutEvidence cut{};
    Ptr<ID3D12Resource> motion, depth;
    UINT width = 0, height = 0; // actual motion/depth extent
    UINT outputWidth = 0, outputHeight = 0; // colour/camera/interpolation extent
    bool nativeGuideLayout = false;
    bool reset = false;
    // Source/flow/layout continuity, independent of the quality gate recovering.
    bool bridgeReset = true;
    // Convention of these prepared textures, including neutral .5 fallback.
    bool depthReversed = false;
    // The strict quality gate may warn before FG's bounded-confidence policy
    // rejects the sample. Consumers may use only the resources retained below;
    // cuts, invalid/stale samples and sustained poor confidence export no guides.
    bool lowConfidence = false;
    bool f5QualityResume = false;
    bool f5CleanRecovery = false;
    bool f5LocalConfidence = false;

    void ApplyF5Confidence(bool useF5,const LegacyGuideSafety::Decision& safety,
                           const LegacyGuideSafety::FrameStamp& frame,bool pipelined)
    {
        f5LocalConfidence=false;
        if(!useF5)return;
        const bool matched=LegacyGuideSafety::Valid(submittedFrame) && LegacyGuideSafety::Valid(frame) &&
            LegacyGuideSafety::SameFrame(frame,submittedFrame) &&
            ((safety.currentFrame && safety.ageFrames==0 && safety.sampleSerial==submittedFrame.serial) ||
             (pipelined && safety.delayedUsable && safety.ageFrames==1 &&
              safety.sampleSerial+1==submittedFrame.serial && LegacyGuideSafety::SameSource(safety.sampleFrame,frame)));
        if(!matched || !safety.fgUsable){
            // The Context still owns all GPU resources. Withhold only this
            // export, so existing presenters keep the real frame and never tag
            // unknown/stale motion or reuse a previous guide as a fallback.
            motion.Reset();depth.Reset();preparedMotion=preparedDepth=false;
            return;
        }
        // The current local rejection mask remains on the ordered NR/residual
        // path. XeFG has no generic confidence-mask input; do not invent one.
        f5LocalConfidence=safety.currentFrame && !bridgeReset && !safety.continuityReset;
    }

    bool ResetForNativeFg() const
    {
        return reset || bridgeReset;
    }
    template<class Owner> bool FinishExport(Owner& owner,bool postScaled,
                                           GuideExportObservation* observation=nullptr,
                                           MotionEvidence::FgConsumer consumer=MotionEvidence::FgConsumer()) {
        Lemmylevni::Diagnostics::HostProgress::Scope progress(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrGuideExport, GuideDetail::Export);
        estimate=owner.motionEstimate;resetReason=owner.lastGuideSafety.temporalReason;
        deliveredMotion=estimate.motion;
        auto& receipt=deliveredMotion;
        const auto queue=reinterpret_cast<std::uintptr_t>(owner.queue.Get());
        GuideExportObservation exported{};
        exported.frame=submittedFrame;exported.estimateCurrent=estimate.current;
        exported.observedTick=observation?GetTickCount64():0;
        exported.result=GuideExportResult::MissingTextures;
        exported.receiptStatus=FrameLifecycle::Rejection::ResourceMissing;
        const bool orderedFg=consumer.queue && estimate.source==FrameLifecycle::MotionSource::F5 && estimate.confidence.sampleSerial;
        bool ready=false;
        if(motion && depth) {
            exported.mainChecked=true;
            exported.completed=owner.guideCompletion.value;
            exported.required=estimate.motion.completionValue;
            exported.receiptStatus=owner.guideCompletion.ValidateExport(estimate,submittedFrame.identity,queue,
                owner.guideEpoch,owner.serial,orderedFg);
            ready=exported.receiptStatus==FrameLifecycle::Rejection::None;
            exported.result=ready?GuideExportResult::Ready:GuideExportResult::MotionRejected;
        }
        std::uintptr_t expectedDepth=owner.guideCompletion.depthResource;
        if(ready && (postScaled || nativeGuideLayout)) {
            const auto& recorded=owner.postGuideSubmission;
            const bool independent=nativeGuideLayout && owner.snapshotRecorded;
            const auto expectedFence=reinterpret_cast<std::uintptr_t>(owner.postFence.Get());
            const auto expectedList=reinterpret_cast<std::uintptr_t>(owner.postCmd.Get());
            const bool matches=owner.postGuides && !owner.postSubmissionUnconfirmed && !(nativeGuideLayout && postScaled) &&
                LegacyGuideSafety::Valid(recorded.frame) && LegacyGuideSafety::SameFrame(recorded.frame,submittedFrame) &&
                recorded.native==nativeGuideLayout && recorded.serial && recorded.serial==owner.postSerial &&
                recorded.queue==queue && recorded.list && recorded.list==expectedList &&
                recorded.fence && recorded.fence==expectedFence && recorded.motion && recorded.depth &&
                recorded.motion!=recorded.depth &&
                (!nativeGuideLayout || independent || (recorded.motion==receipt.resource && recorded.depth==expectedDepth));
            if(!matches) {
                ready=false;
                exported.receiptStatus=owner.postSubmissionUnconfirmed?FrameLifecycle::Rejection::ProducerUnsubmitted:
                    FrameLifecycle::Rejection::OwnerConflict;
            } else {
                exported.postChecked=true;
                exported.postCompleted=GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return owner.postFence->GetCompletedValue(); });
                if(independent) {
                    // Post only read the original pair. These separate COMMON
                    // snapshots remain valid while a healthy post list is pending.
                    ready=exported.postCompleted!=UINT64_MAX &&
                        recorded.motion!=receipt.resource && recorded.depth!=receipt.resource &&
                        recorded.motion!=expectedDepth && recorded.depth!=expectedDepth;
                    if(!ready)exported.receiptStatus=exported.postCompleted==UINT64_MAX?
                        FrameLifecycle::Rejection::DeviceRemoved:FrameLifecycle::Rejection::OwnerConflict;
                } else {
                    // The post list is the final writer/state-restoring producer.
                    receipt.resource=recorded.motion;expectedDepth=recorded.depth;
                    receipt.commandList=recorded.list;receipt.completionFence=recorded.fence;
                    receipt.recordingGeneration=receipt.descriptorGeneration=receipt.completionValue=recorded.serial;
                    exported.postRequired=recorded.serial;
                    exported.receiptStatus=FrameLifecycle::Validate(submittedFrame.identity,receipt,
                        {queue,exported.postCompleted,owner.guideEpoch,owner.postSerial,!orderedFg});
                    ready=exported.receiptStatus==FrameLifecycle::Rejection::None;
                }
            }
            exported.result=ready?GuideExportResult::Ready:GuideExportResult::PostRejected;
        }
        if(ready && orderedFg && receipt.resource==reinterpret_cast<std::uintptr_t>(motion.Get()) &&
           expectedDepth==reinterpret_cast<std::uintptr_t>(depth.Get()) &&
           !consumer.Order(receipt,exported.postRequired ? exported.postCompleted : exported.completed)) {
            ready=false;
            exported.receiptStatus=FrameLifecycle::Rejection::ProducerPending;
            exported.result=exported.postRequired ? GuideExportResult::PostRejected : GuideExportResult::MotionRejected;
        }
        if(!ready || receipt.resource!=reinterpret_cast<std::uintptr_t>(motion.Get()) ||
           expectedDepth!=reinterpret_cast<std::uintptr_t>(depth.Get())) {
            if(ready)exported.result=GuideExportResult::ResourceMismatch;
            const auto key=LmvEvidence::Owner(LmvEvidence::Source(LmvEvidence::LocalFrame(submittedFrame.identity,LmvEvidence::Current()),
                submittedFrame.source.identity,submittedFrame.source.generation),submittedFrame.epoch);
            using Rejection=FrameLifecycle::Rejection;
            LmvEvidence::Details d{};d.valid=d.Detail|d.Phase;
            d.detail=static_cast<unsigned>(exported.receiptStatus);d.phase=static_cast<unsigned>(exported.result);
            if(exported.postChecked || exported.mainChecked){
                d.valid|=d.Observed;
                d.observed=exported.postChecked?exported.postCompleted:exported.completed;
                const auto required=exported.postChecked?exported.postRequired:exported.required;
                if(required){d.valid|=d.Expected;d.expected=required;}
            }
            if(exported.receiptStatus==Rejection::FrameMismatch){
                // The validator can also report FrameMismatch for confidence/previous-frame failures.
                // Report the compared current and submitted frames without inventing a subtype.
                d.valid|=d.Expected|d.Observed|d.Role;
                d.expected=submittedFrame.identity.renderFrameId;d.observed=exported.estimateCurrent.renderFrameId;
                d.role=receipt.identity.renderFrameId;
            }else if(exported.receiptStatus==Rejection::GenerationMismatch){
                d.valid|=d.Expected|d.Observed;
                const bool session=submittedFrame.identity.sessionGeneration!=receipt.identity.sessionGeneration;
                d.expected=session?submittedFrame.identity.sessionGeneration:submittedFrame.identity.swapchainGeneration;
                d.observed=session?receipt.identity.sessionGeneration:receipt.identity.swapchainGeneration;
            }else if(exported.receiptStatus==Rejection::ResourceStale || exported.receiptStatus==Rejection::DescriptorStale){
                d.valid|=d.Expected|d.Observed;
                const bool resource=exported.receiptStatus==Rejection::ResourceStale;
                d.expected=resource?owner.guideEpoch:(exported.postChecked?owner.postSerial:owner.serial);
                d.observed=resource?receipt.resourceGeneration:receipt.descriptorGeneration;
            }
            const bool pending=exported.receiptStatus==Rejection::ProducerPending ||
                (exported.result==GuideExportResult::MissingTextures && !submittedFrame.serial);
            LmvEvidence::Decision(LmvEvidence::Site::GuideExportDecision,key,d,pending?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed);
            if(observation)*observation=exported;
            motion.Reset();depth.Reset();preparedMotion=preparedDepth=false;
            return false;
        }
        owner.lastExportedMotion=motion;owner.lastExportedDepth=depth;
        if(observation)*observation=exported;
        return true;
    }
};
struct SourceAttempt {DlssNr::LegacyFrame::SourceStamp source;};
Context* context=nullptr;struct Lock{};
inline Guides LastGuides()
{
    Lock g;
    Guides guides;
    if (context)
    {
        guides.provenance = context->frameToken;
        guides.motion = context->lastExportedMotion;
        guides.depth = context->lastExportedDepth;
    }
    return guides;
}
using ID3D12Device=Device;
std::vector<Context*> contexts;
inline bool Follow(ID3D12Device* device, ID3D12CommandQueue* queue)
{
    for(auto* owner:contexts)owner->PollNrRetirement();
    static UINT moves = 0;
    if (context && context->device.Get() != device)
    {
        if(context->guidesLeased.load() || !context->WaitForFrame(0))return false;
        context->BeforeResize();
        context = nullptr;
        for (auto c : contexts)
            if (c->device.Get() == device)
                context = c;
        if (++moves <= 3 || moves % 300 == 0)
            LOG_INFO("NR without upscaling: the game presents from another D3D12 device ({})", moves);
    }
    if (!context)
        context = contexts.emplace_back(new Context(device, queue));
    if (context->guidesLeased.load())
        return false; // Includes the current queue and other queues on the same device.
    if (context->guideResizePending){
        if(!context->WaitForFrame(0))return false;
        context->BeforeResize();
    }
    if (context->queue.Get() == queue)
        return true;
    if (!context->Resume())
        return false;
    if (!context->WaitForFrame(0))return false; // Old queue can be waiting behind this Present.
    if (context->daniel && !context->daniel->Rebind(queue)) return false;
    context->danielQueue=queue;
    context->danielCookie=0;
    context->InvalidateNeuralHistory();context->InvalidateResidualHistory();
    context->AdvanceSourceEpoch();context->sourceHistory.Invalidate();
    context->guideResetPending=true;
    context->queue = queue;
    if (++moves <= 3 || moves % 300 == 0)
        LOG_INFO("NR without upscaling: the game presents from another D3D12 queue ({})", moves);
    return true;
}
bool ExportSwap(Guides* guides,bool nrFirst=false,unsigned serialAdvance=1,Queue* reader=nullptr,GuideReadLease* externalLease=nullptr){
    const auto fgReader=MotionEvidence::FgConsumer::On<Fence>(reader);GuideReadLease scope;auto* fgLease=externalLease?externalLease:&scope;
    const auto serialBefore=context->serial-std::min<std::uint64_t>(context->serial,serialAdvance);
    SourceAttempt attempt{context->guideSource};
    if(nrFirst){
        context->postSerial=context->serial;
        const bool native=context->postNativeGuides;
        context->postGuideSubmission={context->submittedGuideFrame,reinterpret_cast<std::uintptr_t>(context->queue.Get()),
            reinterpret_cast<std::uintptr_t>(context->postCmd.Get()),reinterpret_cast<std::uintptr_t>(context->postFence.Get()),
            reinterpret_cast<std::uintptr_t>(native?context->motion.Get():context->legacyFsr.FullMotion()),
            reinterpret_cast<std::uintptr_t>(native?context->depth.Get():context->legacyFsr.FullDepth()),context->postSerial,native};
    }
        if (guides && !context->stopped && context->lastFlowValid)
        {
            if(LegacyGuideSafety::Valid(context->submittedGuideFrame) &&
               context->submittedGuideFrame.source==attempt.source && context->guideSource==attempt.source &&
               context->submittedGuideFrame.epoch==context->guideEpoch &&
               context->submittedGuideFrame.serial==context->serial && context->serial-serialBefore==1 &&
               context->submittedGuideFrame.width==context->width && context->submittedGuideFrame.height==context->height &&
               context->frameToken.owner==reinterpret_cast<std::uintptr_t>(context) &&
               context->frameToken.source==attempt.source.identity &&
               context->frameToken.generation==attempt.source.generation){
                guides->provenance=context->frameToken;
                guides->submittedFrame=context->submittedGuideFrame;
                guides->cut=context->currentCut;
                const auto& safety=context->lastGuideSafety;
                guides->f5QualityResume=context->lastUsesF5 && context->lastMfgEligible &&
                    safety.currentFrame && safety.eligible && safety.resetHistory &&
                    safety.reason==LegacyGuideSafety::Reason::Ready &&
                    safety.sampleSerial==guides->submittedFrame.serial &&
                    LegacyGuideSafety::SameFrame(context->lastGuideFrame,guides->submittedFrame);
            } else {
                guides->stage=GuideStage::StampMismatch;
                return false;
            }
            guides->motion = context->motion;
            guides->depth = context->depth;
            if(context->snapshotRecorded){
                guides->motion=context->snapshotMotion;
                guides->depth=context->snapshotDepth;
            }
            guides->width = context->width;
            guides->height = context->height;
            guides->outputWidth = context->width;
            guides->outputHeight = context->height;
            if(nrFirst){
                guides->outputWidth = context->postWidth;
                guides->outputHeight = context->postHeight;
                guides->nativeGuideLayout = context->postNativeGuides;
                if(!guides->nativeGuideLayout){
                    guides->motion = context->legacyFsr.FullMotion();
                    guides->depth = context->legacyFsr.FullDepth();
                    guides->width = context->postWidth;
                    guides->height = context->postHeight;
                }
            }
            guides->preparedMotion=guides->motion.Get()!=nullptr;
            guides->preparedDepth=guides->depth.Get()!=nullptr;
            if (!guides->preparedMotion || !guides->preparedDepth) {
                guides->stage=GuideStage::MissingTextures;
                guides->motion.Reset();
                guides->depth.Reset();
                return false;
            }
            guides->stage = context->lastMfgEligible ? GuideStage::Ready :
                context->lastGuideSafety.reason == LegacyGuideSafety::Reason::SceneCut ?
                    GuideStage::SceneCut : GuideStage::LowConfidence;
            guides->reset = context->lastReset;
            const bool layoutChanged=context->ObserveGuideLayout(guides->nativeGuideLayout,
                guides->width,guides->height,guides->outputWidth,guides->outputHeight);
            guides->bridgeReset = context->lastBridgeReset || layoutChanged;
            guides->reset = guides->reset || layoutChanged;
            guides->depthReversed = context->lastGuideDepthReversed;
            guides->lowConfidence = !context->lastMfgEligible;
            const auto& safety=context->lastGuideSafety;
            guides->f5CleanRecovery=context->lastUsesF5 && guides->lowConfidence && !guides->bridgeReset &&
                safety.reason==LegacyGuideSafety::Reason::Recovering && safety.currentFrame && !safety.continuityReset &&
                safety.sampleSerial==guides->submittedFrame.serial &&
                LegacyGuideSafety::SameFrame(context->lastGuideFrame,guides->submittedFrame);
            guides->ApplyF5Confidence(context->lastUsesF5,safety,context->lastGuideFrame,context->pipelined);
            if (context->lastMfgEligible) {
                const bool ready=guides->FinishExport(*context,nrFirst && !guides->nativeGuideLayout,&context->lastGuideExport,fgReader);
                if(ready && fgReader.queue && guides->estimate.confidence.sampleSerial) {
                    fgLease->Acquire(context->guidesLeased);
                    if(fgReader.queue!=guides->deliveredMotion.producerQueue) {
                        context->crossQueueMotion=guides->motion;context->crossQueueDepth=guides->depth;
                    }
                }
                return ready;
            }
            guides->FinishExport(*context,nrFirst && !guides->nativeGuideLayout,&context->lastGuideExport);
        }
    return false;
}
bool ExportResource(Guides* guides, GuideReadLease* lease=nullptr){
    const auto source=context->guideSource;const auto serialBefore=context->serial-1;
        if (guides && !context->stopped && context->lastFlowValid)
        {
            if(context->serial!=serialBefore+1 || context->submittedGuideFrame.serial!=context->serial ||
               context->submittedGuideFrame.source!=source ||
               context->submittedGuideFrame.identity!=context->CurrentFrameIdentity())return true;
            guides->provenance = context->frameToken;
            guides->submittedFrame = context->submittedGuideFrame;
            guides->motion = context->motion;
            guides->depth = context->depth;
            if(context->snapshotRecorded){
                guides->motion=context->snapshotMotion;
                guides->depth=context->snapshotDepth;
            }
            guides->width = context->width;
            guides->height = context->height;
            guides->outputWidth = context->width;
            guides->outputHeight = context->height;
            guides->lowConfidence = !context->lastMfgEligible;
            guides->reset = context->lastReset;
            const bool layoutChanged=context->ObserveGuideLayout(false,guides->width,guides->height,
                guides->outputWidth,guides->outputHeight);
            guides->bridgeReset = context->lastBridgeReset || layoutChanged;
            guides->reset = guides->reset || layoutChanged;
            guides->depthReversed = context->lastGuideDepthReversed;
            guides->ApplyF5Confidence(context->lastUsesF5,context->lastGuideSafety,context->lastGuideFrame,false);
            guides->FinishExport(*context,false,&context->lastGuideExport);
            if (lease && guides->motion && guides->depth)
                lease->Acquire(context->guidesLeased);
        }
    return true;
}
}
void Require(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
// Run both color decisions from Context::Frame. Bridge textures have the same
// eight-bit format regardless of the original Vulkan/WGL transfer observation.
static void DanielPresentTransfer()
{
    using namespace DlssNr::LegacyFrame;
    constexpr int DXGI_FORMAT_R8G8B8A8_UNORM=28, DXGI_FORMAT_B8G8R8A8_UNORM=87;
    const auto check = [&](Transport transport, SourceStamp source, bool knownSdr,
                           bool legacyExpected, bool fastExpected, const char* label) {
        struct { int Format = DXGI_FORMAT_R8G8B8A8_UNORM; } desc;
        struct { bool danielEncodedSdr = false; } f;
        const bool sourceSdr=DlssNr::LegacyFrame::SourceSdr(source,knownSdr,
            desc.Format==DXGI_FORMAT_R8G8B8A8_UNORM || desc.Format==DXGI_FORMAT_B8G8R8A8_UNORM);
        f.danielEncodedSdr = DlssNr::LegacyFrame::DanielPresentSdr(transport, source, knownSdr);
        Require(sourceSdr == legacyExpected && f.danielEncodedSdr == fastExpected, label);
    };
    const SourceStamp bridge{19,1};
    check(Transport::Vulkan, bridge, true, true, true, "sRGB Vulkan swapchain");
    check(Transport::Vulkan, bridge, false, true, false, "non-sRGB Vulkan swapchain with RGBA8 crossing");
    check(Transport::OpenGL, bridge, true, true, true, "confirmed WGL SDR");
    check(Transport::OpenGL, bridge, false, true, false, "unknown or negative WGL transfer with RGBA8 crossing");
    SwapchainColor dxgi;
    dxgi.Created(32,32,Format::Rgba8,20);
    for (auto transport : {Transport::Dx11, Transport::Dx12})
        check(transport, dxgi.source, false, true, true, "compatible default DXGI SDR");
    check(Transport::Dx12, {}, false, true, false, "untagged DXGI resource has no producer proof");
    dxgi.Set(true);
    check(Transport::Dx11, dxgi.source, false, true, true, "explicit DXGI SDR from the source stamp");
    check(Transport::Vulkan, dxgi.source, false, true, false, "Vulkan cannot borrow a DXGI default or tag");
    dxgi.Set(false);
    for (auto transport : {Transport::Dx11, Transport::Dx12})
        check(transport, dxgi.source, true, false, false, "explicit DXGI HDR overrides SDR hint");
}

// Additive E2 cases; the pre-existing Context fixture and all its cases remain intact.
static std::uint64_t F5AutoSwitchCount(){
#ifdef HAS_F5_AUTO_FFX115
    using namespace Lemmylevni::Measure;
    return Totals[static_cast<std::size_t>(Counter::F5AutoFfx)].load();
#else
    return 0; // The old production has no auto-FFX counter or transition.
#endif
}
static void F5AutoFfxCase(AmdPresentExperimental::Context& c,const std::string& test){
    using namespace AmdPresentExperimental;
    using Reset=FrameLifecycle::ResetReason;
    auto& config=*Config::Instance();
    config.LegacyFlowEngine.value=1;config.F5AutoFfxPercent.value=0;
    for(unsigned i=0;i<4;++i){c.Step();Guides g;ExportSwap(&g);}
    Require(c.lastUsesF5&&c.f5Flow&&c.lastMfgEligible,"steady F5 fixture did not initialize");
    const auto startSwitches=F5AutoSwitchCount();
    if(test=="e2-disabled-stream"){
        std::string events;
        for(unsigned i=0;i<1000;++i){
            c.f5Flow->unreliablePercent=(i/120)%2?20:0;
            c.f5Flow->cut=i==731;
            c.Step();Guides g;const bool ready=ExportSwap(&g);
            events+=char('0'+c.lastUsesF5);events+=char('0'+ready);events+=char('0'+g.ResetForNativeFg());
            events+=char('0'+(g.motion.Get()==c.motion.Get()));events+=char('0'+(g.depth.Get()==c.depth.Get()));
            Require(c.loggedFlowProvider=="F5"&&F5AutoSwitchCount()==startSwitches,"disabled stream changed provider");
        }
        std::cout<<"disabled_frames=1000 auto_switches=0 provider_export_reset_motion_depth="<<events<<"\n";
        return;
    }
    Require(test=="e2-auto-240","unknown E2 safety case");
    config.F5AutoFfxPercent.value=30;
    unsigned rejected=0,providerResets=0;std::uint64_t at239=0,at240=0;
    for(unsigned i=1;i<=240;++i){
        // First 120 measured decisions are clean; the next 120 are rejected by
        // the real confidence gate. No synthetic lastMfgEligible assignment.
        c.f5Flow->unreliablePercent=i>120?20:0;
        c.Step();
        Require(c.lastGuideFrame.boundaryReason==Reset::None&&c.lastFlowValid,
                "counted stream unexpectedly contains warmup or boundary frames");
        rejected+=!c.lastMfgEligible;
        Require(c.lastMfgEligible==(i<=120),"real F5 gate did not produce exactly 50 percent rejection");
        Require(c.lastUsesF5&&c.loggedFlowProvider=="F5","transition replaced the decision-240 producer");
        if(i<240)Require(F5AutoSwitchCount()==startSwitches,"auto-FFX transition occurred before 240 decisions");
        if(i==239)at239=F5AutoSwitchCount()-startSwitches;
        if(i==240)at240=F5AutoSwitchCount()-startSwitches;
    }
    // Exercise the production RecordFlow warmup threshold as well as selection.
    // ResetReason::ProviderReinit is counted separately from old FFX warmup.
    c.simulateFfxWarmup=true;
    c.Step();
    const bool provider241=c.loggedFlowProvider=="FFX"&&!c.lastUsesF5;
    const bool boundary241=c.lastGuideFrame.boundaryReason==Reset::ProviderReinit;
    std::cout<<"counted_decisions=240 rejected="<<rejected<<" counter_239="<<at239<<" counter_240="<<at240
             <<" provider_241="<<c.loggedFlowProvider<<" provider_reinit_241="<<boundary241<<"\n";
    Require(at240==1,"actual production did not emit its single F5-AUTO-FFX count on decision 240");
    Require(provider241&&boundary241&&c.lastBridgeReset,"frame 241 did not select FFX through ProviderReinit");
    Require(c.lastF5Preparation==F5Preparation::State::Idle,"existing F5 preparation was not invalidated");
    providerResets+=boundary241;
    unsigned historyResets=c.lastBridgeReset,providerHistoryResets=boundary241&&c.lastBridgeReset;
    for(unsigned i=0;i<600;++i){
        c.Step();
        providerResets+=c.lastGuideFrame.boundaryReason==Reset::ProviderReinit;
        historyResets+=c.lastBridgeReset;
        providerHistoryResets+=(c.lastGuideFrame.boundaryReason==Reset::ProviderReinit)&&c.lastBridgeReset;
        Require(!c.lastUsesF5&&c.loggedFlowProvider=="FFX","latched production provider oscillated");
        Require(F5AutoSwitchCount()-startSwitches==1,"latched production emitted another auto transition");
    }
    Require(providerResets==1&&providerHistoryResets==1,"provider transition reset repeated after auto-FFX");
    std::cout<<"following_frames=600 provider=FFX auto_switches=1 provider_reinit="<<providerResets
             <<" provider_history_resets="<<providerHistoryResets<<" all_history_resets="<<historyResets
             <<" other_warmup_resets="<<(historyResets-providerHistoryResets)<<" oscillations=0\n";
}


int main(int argc,char** argv){
    using namespace AmdPresentExperimental;
    try {
        Require(argc==2,"A case is required");const std::string test=argv[1];Context c;context=&c;
        if(test.starts_with("e2-")){F5AutoFfxCase(c,test);}
        else if(test.starts_with("b1-")){
            if(test=="b1-legacy")Config::Instance()->LegacyFlowEngine.value=0;
            // Initialize the optical pair and export layout before counting a steady stream.
            for(unsigned i=0;i<4;++i){c.Step();Guides g;ExportSwap(&g);}
            c.orderedFg=true;
            unsigned exports=0,resets=0,local=0,withheld=0;bool cutReset=false,unsafeCutExport=false;
            std::string events;
            if(test=="b1-steady" || test=="b1-cut"){
                c.f5Flow->unreliablePercent=5;
                for(unsigned i=1;i<=600;++i){
                    c.queue->order.clear();
                    c.f5Flow->cut=test=="b1-cut" && i==300;
                    c.orderedFg=true;c.Step({71,3},true);
                    Guides g;const bool ready=ExportSwap(&g,false,1,c.queue.Get());
                    Require(c.queue->order==std::vector<char>({'P','S','T','F'}),"cut prefix/signal did not precede tail");
                    if(test=="b1-cut" && i==300) {
                        cutReset=g.ResetForNativeFg();unsafeCutExport=ready && !cutReset;
                        std::cout<<"cut_frame=300 exported="<<ready<<" reset="<<g.ResetForNativeFg()
                                 <<" unsafe_cut_exports="<<unsafeCutExport<<" current_cut="<<bool(c.currentCut.submitSerial)<<"\n";
                    }
                    if(ready){
                        ++exports;
                        Require(g.motion.Get()==c.motion.Get() && g.depth.Get()==c.depth.Get() &&
                            g.estimate.confidence.identity==g.estimate.previous &&
                            g.estimate.confidence.completedFenceValue==c.serial-1 &&
                            g.deliveredMotion.completionValue==c.serial &&
                            c.fenceStorage.completed==c.serial-1,
                            "lost resource or forged current confidence/completion");
                        GuideReadLease lease;Guides resource;ExportResource(&resource,&lease);
                        Require(!lease.Held() && !resource.motion,"resource/CPU path exported pending guides");
                    }else ++withheld;
                    if(g.ResetForNativeFg()){++resets;events+=std::to_string(i)+",";}
                    if(g.f5LocalConfidence)++local;
                }
                std::cout<<"frames=600 exports="<<exports<<" withheld="<<withheld<<" resets="<<resets
                         <<" reset_frames="<<events<<" local="<<local
                         <<" prefix_execute_calls="<<c.queue->prefixSignals<<" tail_execute_calls=600"
                         <<" queue_order=prefix_execute,cut_signal,tail_execute,frame_signal mocked_prefix_execute_total_ns="<<c.queue->prefixCpuNs<<" gpu_executed=0\n";
                Require(exports>=594 && !local,"600-frame pipelined export/identity acceptance failed");
                if(test=="b1-steady")Require(exports==600 && !resets,"steady motion reset provider");
                else {
                    Require(cutReset && !unsafeCutExport,"cut frame exported without its own reset");
                    Require(events=="300,301,302,303,","cut/reset outside the cut and optical recovery window");
                }
            }else if(test=="b1-race" || test=="b1-cut-race"){
                c.BeginGuideBudget(0,NC::now);
                c.fenceStorage.finishAfterRead=true;
                const bool cutLate=test=="b1-cut-race";
                c.queue->completeCut=!cutLate;c.cutPrefix.completion.finishAfterRead=cutLate;
                c.f5Flow->cut=cutLate;
                const auto reads=c.fenceStorage.reads,cutReads=c.cutPrefix.completion.reads;
                c.Step({71,3},true);Guides g;const bool ready=ExportSwap(&g,false,1,c.queue.Get());
                Require(c.guideCompletion.value==c.serial-1 && c.fenceStorage.completed==c.serial &&
                    c.fenceStorage.reads==reads+1 && c.cutPrefix.completion.reads==cutReads+1,
                    "multiple or unfrozen decision observations");
                Require(ready==!cutLate && !g.ResetForNativeFg() &&
                    c.cutPrefix.completion.completed==c.serial &&
                    c.lastGuideSafety.delayedUsable==!cutLate,"fence progress changed the fixed decision");
                std::cout<<"producer_observed="<<c.guideCompletion.value<<" live="<<c.fenceStorage.completed
                         <<" cut_late="<<cutLate<<" export="<<ready<<" reset="<<g.ResetForNativeFg()
                         <<" unsafe_cut_exports="<<(cutLate && ready)<<" producer_reads=1 cut_reads=1\n";
            }else if(test=="b1-snapshot-observation"){
                Fence early;ID3D12Resource mv,z;
                c.motion->state=c.depth->state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
                c.snapshotMotion=&mv;c.snapshotDepth=&z;c.snapshotFence=&early;c.queue->early=&early;c.requestSnapshots=true;
                c.queue->completeSnapshot=true;c.Step({71,3},true,true);c.Step({71,3},true,true);c.Step({71,3},true,true);
                c.queue->completeSnapshot=false;early.finishAfterRead=true;
                const auto reads=early.reads;c.Step({71,3},true,true);
                Guides g;Require(ExportSwap(&g,false,1,c.queue.Get()) &&
                    c.guideCompletion.fence==reinterpret_cast<uintptr_t>(&early) && early.reads==reads+1 &&
                    c.guideCompletion.value==c.serial-1 && early.completed==c.serial &&
                    g.deliveredMotion.completionFence==reinterpret_cast<uintptr_t>(&early) && !g.ResetForNativeFg(),
                    "snapshot completion replaced by main/cut fence");
                std::cout<<"mochizuki_producer=snapshot snapshot_reads=1 main_used=0 cut_used_as_producer=0 export=1 reset=0\n";
            }else if(test=="b1-queue"){
                c.Step({71,3},true);const auto before=c.waits;
                Guides same,other,failed,cpu;
                const auto strict=MotionEvidence::Validate(c.motionEstimate,c.lastGuideFrame.identity,
                    reinterpret_cast<std::uintptr_t>(c.queue.Get()),c.fenceStorage.completed,c.guideEpoch,c.serial);
                const bool onSame=ExportSwap(&same,false,1,c.queue.Get());
                auto sameReceipt=c.lastGuideExport.receiptStatus;
                Queue foreign;const bool ordered=ExportSwap(&other,false,1,&foreign);
                foreign.failGpuWait=true;const bool failedWait=ExportSwap(&failed,false,1,&foreign);
                const bool onCpu=ExportSwap(&cpu);
                std::cout<<"strict="<<FrameLifecycle::Name(strict)<<" same_export="<<onSame
                    <<" same_receipt="<<FrameLifecycle::Name(sameReceipt)<<" foreign_export="<<ordered
                    <<" gpu_wait_calls="<<foreign.gpuWaits<<" failed_wait_export="<<failedWait
                    <<" unknown_consumer_export="<<onCpu<<" cpu_waits="<<c.waits-before<<"\n";
                Require(strict==FrameLifecycle::Rejection::ProducerPending && onSame && sameReceipt==FrameLifecycle::Rejection::None &&
                    ordered && !failedWait && !onCpu && c.waits==before && !c.queue->gpuWaits && foreign.gpuWaits==2 &&
                    foreign.waitedFence==c.fence.Get() && foreign.waitedValue==c.serial && c.fenceStorage.completed==c.serial-1,
                    "pending receipt queue ordering failed");
            }else if(test=="b1-post-reader"){
                c.Step({71,3},true);Fence post;c.postFence=&post;
                Queue other;GuideReadLease lease;Guides output;
                Require(ExportSwap(&output,true,1,&other,&lease),"pending final post writer refused");
                Require(other.gpuWaits==1 && other.waitedFence==&post && other.waitedValue==c.postSerial &&
                    !post.completed && output.deliveredMotion.resource==reinterpret_cast<std::uintptr_t>(c.legacyFsr.FullMotion()),
                    "consumer ordered wrong post fence, value or texture");
                Require(lease.Held() && !c.CanRecordNext(),"write before tag/Present release");
                lease.Release();auto& uses=FrameLifecycle::Dx12::Uses();
                uses.busy=output.depth.Get();Require(!c.CanRecordNext(),"write over unfinished vendor depth read");
                uses.busy=output.motion.Get();Require(!c.CanRecordNext(),"write over unfinished vendor motion read");
                uses.busy=nullptr;Require(c.CanRecordNext() && !c.crossQueueMotion && !c.crossQueueDepth,
                    "outputs not released after both SDK reads completed");
                Guides cpu;Require(!ExportSwap(&cpu,true,1) && !cpu.motion,"pending post exposed to CPU");
                std::cout<<"post_waits=1 waited_final_writer=1 post_completed=0 lease_blocks=1 motion_depth_read_blocks=2\n";
#ifdef B1_ADMISSION_COUNTERS
            }else if(test=="b1-counters"){
                LegacyGuideSafety::AdmissionCounters counts;LegacyGuideSafety::Decision d;
                for(unsigned mode=0;mode<3;++mode){
                    d.reason=mode==0?LegacyGuideSafety::Reason::Pending:LegacyGuideSafety::Reason::Ready;
                    d.delayedUsable=d.fgUsable=mode==1;
                    const unsigned start=mode*700+1;
                    for(unsigned i=0;i<700;++i){
                        const bool expected=i==0 || i==600;
                        Require(counts.Observe(start+i,d,mode==1)==expected,"counter log interval");
                        Require(!counts.Observe(start+i,d,mode==1),"duplicate frame counted");
                    }
                }
                Require(counts.pending.total==700 && counts.delayed.total==700 && counts.fallback.total==700,
                    "independent event totals lost");
                const auto high=LegacyGuideSafety::ConfidenceThresholds::Bounded(1000,1000);
                const auto low=LegacyGuideSafety::ConfidenceThresholds::Bounded(0,1000);
                Require(high.enter==100 && high.exit==99 && low.enter==1 && !low.exit,"invalid percentage bounds");
                LegacyGuideSafety::Gate gate;
                LegacyGuideSafety::Sample sample;
                sample.flowValid=true;sample.frame={{71,3},1,0,10,10};
                sample.thresholds=LegacyGuideSafety::ConfidenceThresholds::Bounded(25,18);
                sample.counters.pixels=100;
                for(unsigned i=1;i<=10;++i){
                    sample.frame.serial=i;
                    const auto unreliable=i<=3?20u:i<=6?25u:i==7?19u:18u;
                    sample.counters.unreliable=sample.counters.rejected=sample.counters.weakEvidence=unreliable;
                    Require(gate.Publish(sample,{9,i},{9,i}),"configured sample lost");
                    Require(gate.Evaluate(sample.frame).confidenceDegraded==(i>=6 && i<=9),"configured three-frame hysteresis");
                }
#endif
            }else if(test=="b1-cut-warmup"){
                c.f5Flow->valid=false;
                c.queue->order.clear();c.Step({72,1},true);
                Guides g;Require(!ExportSwap(&g,false,1,c.queue.Get()) && !g.motion && !g.depth &&
                    c.queue->order==std::vector<char>({'P','S','T','F'}) && c.cutPrefix.ReadyCount()==1,
                    "first luma/cut submission leaked an uninitialized motion pair");
                std::cout<<"first_optical_pair=0 prefix_signaled=1 cut_ready=1 guide_export=0\n";
            }else if(test=="b1-cut-budget"){
                Require(MotionEvidence::RemainingMs(16,0,13100000,false)==3 &&
                    MotionEvidence::RemainingMs(16,0,13100000,true)==2,"legacy/cut fractional grant");
                for(unsigned spent:{13u,16u}){
                    eventApi={};eventApi.complete=false;eventApi.wake=WAIT_TIMEOUT;NC::now=1000000000;
                    c.BeginGuideBudget(16,NC::now);
                    NC::now+=spent*1000000ull;
                    c.queue->completeCut=false;
                    const auto begin=NC::now;
                    c.Step({71,3},true);Guides out;
                    const auto blocked=unsigned((NC::now-begin)/1000000ull);
                    Require(!ExportSwap(&out,false,1,c.queue.Get()) && !out.motion &&
                        c.lastGuideSafety.reason==LegacyGuideSafety::Reason::Pending,"late cut escaped");
                    Require(blocked==16-spent && c.RemainingGuideBudget()==0 &&
                        spent+blocked<=16,"cut added a fresh per-stage timeout");
                    std::cout<<"earlier_present_wait="<<spent<<" cut_wait="<<blocked
                             <<" post_remaining="<<c.RemainingGuideBudget()<<" total="<<spent+blocked<<"\n";
                }
            }else if(test=="b1-cut-late"){
                for(unsigned i=1;i<=600;++i){
                    c.queue->completeCut=i%60!=0;
                    c.Step({71,3},true);Guides out;
                    const bool exported=ExportSwap(&out,false,1,c.queue.Get());
                    Require(exported==(i%60!=0) && !out.ResetForNativeFg(),"cut-readiness/withholding mismatch");
                }
                Require(c.cutPrefix.ReadyCount()==590 && c.cutPrefix.LateCount()==10 &&
                        c.queue->prefixSignals==600,"cut window accounting failed");
                std::cout<<"F5 cut fence: ready=590 late=10 (late → kılavuz ihraç edilmedi)\n";
            }else if(test=="b1-stale"){
                c.Step({71,3},true);Guides previous;
                Require(c.lastGuideSafety.ageFrames==1 && ExportSwap(&previous,false,1,c.queue.Get()),
                    "one-frame positive control not admitted");
                c.f5Flow->skipPublish=true;c.Step({71,3},true);
                Guides g;Require(!ExportSwap(&g,false,1,c.queue.Get()) && !g.motion && !c.lastMfgEligible && c.lastGuideSafety.ageFrames==2,"two-frame old confidence escaped");
                std::cout<<"age1_export=1 age2_export=0 ageFrames="<<c.lastGuideSafety.ageFrames<<"\n";
            }else if(test=="b1-source-resize"){
                for(unsigned i=0;i<2;++i){
                    if(i)++c.width;
                    c.Step({72,1},true);
                    Guides g;Require(!ExportSwap(&g,false,1,c.queue.Get()) && !g.motion && !c.lastMfgEligible && c.lastBridgeReset && g.ResetForNativeFg(),"source/resize lost reset or reused confidence");
                    std::cout<<(i?"resize":"source")<<"_export=0 reset="<<g.ResetForNativeFg()<<"\n";
                    c.Step({72,1});c.Step({72,1});c.Step({72,1});
                }
            }else if(test=="b1-fallback"){
                c.f5Flow->unreliablePercent=20;
                for(unsigned i=0;i<4;++i)c.Step({71,3},true);
                Guides g;const auto exported=ExportSwap(&g,false,1,c.queue.Get());
                std::cout<<"unreliable_percent=20 bad_frames="<<c.lastGuideSafety.confidenceBadFrames
                         <<" fgUsable="<<c.lastGuideSafety.fgUsable<<" exported="<<exported
                         <<" reset="<<g.ResetForNativeFg()<<"\n";
                Require(c.lastGuideSafety.confidenceDegraded && !c.lastGuideSafety.fgUsable &&
                    !g.ResetForNativeFg(),"three bad samples did not suppress F5 without reset");
                Require(!exported && !g.motion && !g.depth,
                    "exclusive F5 producer leaked guides during sustained degradation");
                std::cout<<"T5 Legacy-export acceptance unmet (authorized withholding)\n";
            }else if(test=="b1-legacy"){
                // Serialize output decisions without addresses (ASLR). Pin each event and each resource role.
                for(unsigned i=0;i<8;++i){
                    c.ffiCut=i==3;c.Step();Guides g;const auto ready=ExportSwap(&g);
                    events+=char('0'+ready);events+=char('0'+g.ResetForNativeFg());
                    events+=char('0'+(g.motion.Get()==c.motion.Get()));events+=char('0'+(g.depth.Get()==c.depth.Get()));
                    Require(g.estimate.source==FrameLifecycle::MotionSource::Ffx && !g.f5LocalConfidence,"Legacy resource changed");
                }
                std::cout<<"legacy_export_reset_motion_depth="<<events<<"\n";
                Require(events=="10111011101101111011101110111011","Legacy export/reset sequence changed");
            }else if(test=="b1-pending"){
                c.f5Flow->currentMeasurement_=false;c.Step({71,3},true);Guides g;
                Require(!ExportSwap(&g,false,1,c.queue.Get()) && !g.motion && !c.lastGuideSafety.eligible && !c.lastGuideSafety.fgUsable &&
                    !c.lastGuideSafety.resetHistory && !c.lastGuideSafety.continuityReset && !g.ResetForNativeFg(),
                    "pending measurement reset history");
            }else if(test=="b1-timeline"){
                c.Step({71,3},true);
                unsigned rejects=0;
                for(unsigned i=0;i<7;++i){
                    auto saved=c.guideCompletion;
                    if(i==0)++c.guideCompletion.queue;
                    if(i==1)++c.guideCompletion.fence;
                    if(i==2)++c.guideCompletion.list;
                    if(i==3)++c.guideCompletion.epoch;
                    if(i==4)++c.guideCompletion.identity.renderFrameId;
                    if(i==5)c.guideCompletion.value=UINT64_MAX;
                    if(i==6)--c.guideCompletion.value;
                    Guides g;if(!ExportSwap(&g,false,1,c.queue.Get()) && !g.motion)++rejects;
                    c.guideCompletion=saved;
                }
                Guides good;std::cout<<"invalid_receipts_rejected="<<rejects<<"\n";
                Require(rejects==7 && ExportSwap(&good,false,1,c.queue.Get()),"receipt failed negative or positive controls");
            }
        }else if(test.starts_with("wait-")){
            const bool f5=test=="wait-f5" || test=="wait-f5-cut";
            Config::Instance()->LegacyFlowEngine.value=f5?1:0;
            Fence early;ID3D12Resource mv,z;
            c.motion->state=c.depth->state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
            c.requestSnapshots=true;c.snapshotFence=&early;c.snapshotMotion=&mv;c.snapshotDepth=&z;
            c.queue->early=&early;c.queue->completeSnapshot=true;
            c.Step({71,3},true,true);c.Step({71,3},true,true);
            c.queue->completeSnapshot=test=="wait-ready";
            c.queue->failSnapshot=test=="wait-signal-failure";
            // Prior work consumed 13 ms from the real frame start. The shortened
            // case also exercises the production cap on a configured value of 40.
            const bool fractionalEntry=test=="wait-fractional-entry";
            const bool fractionalSetup=test=="wait-fractional-setup";
            const bool fractionalPositive=test=="wait-fractional-positive";
            NC::now=1+(test=="wait-expired"?17000000u:fractionalEntry?15900000u:13000000u);
            c.BeginGuideBudget(test=="wait-zero"?0:test=="wait-setup-shortened"?40:-1,1);
            eventApi.create=test!="wait-create-failure";
            eventApi.reset=test!="wait-reset-failure";
            eventApi.arm=test!="wait-arm-failure";
            if(test=="wait-setup-expired")eventApi.setupNs=3000000;
            if(test=="wait-setup-shortened")eventApi.setupNs=2000000;
            if(fractionalSetup)eventApi.setupNs=2900000;
            if(fractionalPositive)eventApi.setupNs=1100000;
            eventApi.wake=(test=="wait-timeout" || test=="wait-timeout-complete" || test=="wait-notification-pending")?WAIT_TIMEOUT:
                          test=="wait-failure"?WAIT_FAILED:WAIT_OBJECT_0;
            eventApi.complete=test!="wait-stale-wake" && test!="wait-timeout" && test!="wait-failure" &&
                              test!="wait-registration-pending";
            eventApi.remove=test=="wait-removed-during";
            if(test=="wait-removed")early.completed=UINT64_MAX;
            // A coincidentally high counter cannot replace the failed current Signal.
            if(test=="wait-signal-failure")early.completed=3;
            if(test=="wait-current-cut")c.ffiCut=true;
            if(test=="wait-f5-cut")c.f5Flow->cut=true;
            const unsigned initialReads=early.reads;
            c.Step({71,3},true,true);
            if(fractionalEntry)
                Require(!eventApi.armCount && eventApi.grants.empty(),"15.9 ms at entry: expected poll only");
            if(fractionalSetup)
                Require(eventApi.armCount==1 && eventApi.grants.empty(),"13 + 2.9 ms after arm: expected no timed wait");
            if(fractionalPositive)
                Require(eventApi.grants==std::vector<unsigned>{1},"13 + 1.1 ms after arm: expected exactly 1 ms");
            c.postNativeGuides=test=="wait-native-post";
            Guides result;const bool ready=ExportSwap(&result,c.postNativeGuides || test=="wait-scaled-post");
            const bool expected=fractionalPositive || test=="wait-native-post" || test=="wait-notification-pending" || test=="wait-delayed" || test=="wait-ready" || test=="wait-f5" ||
                test=="wait-timeout-complete" || test=="wait-setup-shortened" || test=="wait-reuse";
            Require(ready==expected,"snapshot export disagrees with real producer completion");
            Require(!c.stopped && c.waits==0 && c.fenceStorage.completed==2 && c.fenceStorage.signaled==3 &&
                    c.guideLease.fence==c.fence.Get() && c.guideLease.value==3,
                    "snapshot wait retired or disabled NR");
            if(expected){
                Require(result.motion.Get()==&mv && result.depth.Get()==&z && c.guideCompletion.value==3 &&
                        result.deliveredMotion.completionFence==reinterpret_cast<uintptr_t>(&early) &&
                        result.deliveredMotion.commandList==reinterpret_cast<uintptr_t>(&c.snapshotCommand),
                        "completed guide exported different resource or proof");
            }else if(test=="wait-current-cut"){
                Require(result.motion.Get()==&mv && result.depth.Get()==&z && result.bridgeReset && result.lowConfidence,
                        "completed FFX scene cut lost its reset inputs");
            }else Require(!result.motion && !result.depth,"unproven textures escaped to SDK");
            if(test=="wait-current-cut" || test=="wait-f5-cut")
                Require(result.cut.submitSerial==3 && c.lastGuideSafety.reason==LegacyGuideSafety::Reason::SceneCut,
                        "delayed current scene cut omitted from reset");
            if(f5)Require(c.lastGuideSafety.currentFrame,"delayed F5 sample lost its frame identity");
            const bool skip=test=="wait-ready" || test=="wait-zero" || test=="wait-expired" ||
                test=="wait-signal-failure" || test=="wait-removed" || fractionalEntry;
            const bool attempted=!skip && eventApi.create && eventApi.arm && eventApi.reset &&
                                 test!="wait-setup-expired" && !fractionalSetup;
            const unsigned expectedGrant=(test=="wait-setup-shortened" || fractionalPositive)?1:3;
            Require(eventApi.grants==(attempted?std::vector<unsigned>{expectedGrant}:std::vector<unsigned>{}),
                    "wait grant did not use the shared deadline after setup");
            Require(c.completionWaited==attempted && c.completionWaitUs>=expectedGrant*1000u*attempted,
                    "snapshot wait timing is inaccurate");
            Require(eventApi.createCount==(skip?0u:1u),"unneeded event allocation or missing bounded attempt");
            Require(early.reads-initialReads==(skip?1u:2u),"safety/export did not share final producer sample");
            if(test=="wait-reuse" || test=="wait-registration-pending" || test=="wait-notification-pending" || test=="wait-create-failure"){
                // Begin a fresh source frame with 13 ms of prior work.
                const auto nextStart=NC::now;
                NC::now=nextStart+13000000ull;c.BeginGuideBudget(16,nextStart);
                c.Step({71,3},true,true);
                Require(eventApi.createCount==1 && !eventApi.closeCount,"Context event was allocated per frame");
                Require(eventApi.armCount==(test=="wait-reuse"?2u:test=="wait-create-failure"?0u:1u),"duplicate or missing event registration");
            }
        }else if(test.starts_with("split-")){
            const bool f5=test=="split-f5",missing=test=="split-no-snapshot-fallback";
            Config::Instance()->LegacyFlowEngine.value=f5?1:0;
            Fence early;ID3D12Resource z,exportMv,exportZ;c.depth=&z;
            c.motion->state=c.depth->state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
            c.motion->recordedSource=71;c.depth->recordedSource=93;
            c.requestSnapshots=true;c.snapshotFence=&early;c.snapshotMotion=&exportMv;
            if(!missing){c.snapshotDepth=&exportZ;c.queue->early=&early;}
            c.queue->completeSnapshot=true;c.completePipelined=missing;
            c.Step({71,3},true,true);c.Step({71,3},true,true);
            if(test=="split-pending")c.queue->completeSnapshot=false;
            if(test=="split-signal-failure")c.queue->failSnapshot=true;
            if(test=="split-current-cut")c.ffiCut=true;
            c.Step({71,3},true,true);
            if(missing){
                Require(!c.snapshotRecorded && c.fenceStorage.completed==c.serial &&
                        !c.snapshotCommand.copies,"snapshot allocation fallback used early proof");
            }else{
                Require(c.snapshotCommand.copies==6 && c.waits==0 && c.fenceStorage.completed<c.serial,
                        "snapshot blocked on NR or copy count incorrect");
                Require(c.motion->state==D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE &&
                        c.depth->state==D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE &&
                        exportMv.state==D3D12_RESOURCE_STATE_COMMON && exportZ.state==D3D12_RESOURCE_STATE_COMMON &&
                        exportMv.recordedSource==71 && exportZ.recordedSource==93,"copy or end states incorrect");
                Require(c.guideLease.fence==c.fence.Get() && c.guideLease.value==c.serial,
                        "early completion released NR/native-depth ownership");
            }
            Queue foreign;const auto originalQueue=c.queue;
            if(test=="split-other-queue")c.queue=&foreign;
            if(test=="split-other-fence")c.guideCompletion.fence=reinterpret_cast<uintptr_t>(c.fence.Get());
            if(test=="split-other-depth")c.snapshotDepth=c.depth;
            if(test=="split-other-list")c.guideCompletion.list=reinterpret_cast<uintptr_t>(c.cmd.Get());
            if(test=="split-other-frame")++c.guideCompletion.identity.renderFrameId;
            if(test=="split-other-epoch")++c.guideCompletion.epoch;
            if(test=="split-pending")early.completed=c.serial; // too late for current cut/quality
            Guides result;const bool ready=ExportSwap(&result);
            const bool expected=test=="split-ready" || f5 || missing;
            Require(ready==expected,"wrong split guide admission");
            if(test=="split-current-cut"){
                Require(result.cut.submitSerial==c.serial && result.bridgeReset &&
                        c.lastGuideSafety.reason==LegacyGuideSafety::Reason::SceneCut,
                        "completed producer cut was lost before SDK reset");
            }else if(!expected)Require(!result.motion && !result.depth,"unproven split textures escaped export");
            if(expected){
                Require(result.motion.Get()==(missing?c.motion.Get():&exportMv) &&
                        result.depth.Get()==(missing?c.depth.Get():&exportZ),"wrong exported resource");
                const auto retained=LastGuides();
                Require(retained.motion.Get()==result.motion.Get() && retained.depth.Get()==result.depth.Get(),
                        "shutdown retained NR input instead of the last SDK export");
                if(!missing){
                    GuideReadLease lease;Guides gl;ExportResource(&gl,&lease);
                    Require(lease.Held() && !Follow(c.device.Get(),&foreign),"SDK-held guides re-used on foreign queue");
                    lease.Release();
                    Require(!Follow(c.device.Get(),&foreign),"snapshot fence released pending main-frame owner");
                }
            }
            c.queue=originalQueue;
        }else if(test=="daniel-guides-only"){
            c.danielSession=std::make_unique<DlssNr::Backend::DanielNrBackend>(c.device.Get(),c.queue.Get(),c.danielDirectory);
            c.daniel=c.danielSession.get();
            c.mochizuki=nullptr;
            DanielRuntime::Gpu::refuseOwned=true;
            c.Step();c.Step();
            Require(DanielRuntime::Gpu::ownedAttempts==0 && c.queue->executes==2,
                    "guides without a Daniel recording incorrectly depended on its private queue path");
            Require(c.lastMfgEligible && c.daniel->submitting==2 && c.daniel->submitted==2 &&
                    c.daniel->discards==0,"Daniel guide-only frames lost F5 proof or submission ownership");
        }else if(test=="daniel-declined-no-forward" || test=="daniel-consumer-failed-before-submit"){
            c.danielSession=std::make_unique<DlssNr::Backend::DanielNrBackend>(c.device.Get(),c.queue.Get(),c.danielDirectory);
            c.daniel=c.danielSession.get();
            c.mochizuki=nullptr;c.publicReceipt.cookie=3;
            Detail detail,colour,layers;c.sourceDetail=&detail;c.colourGuard=&colour;c.layers=&layers;
            const bool refused=test=="daniel-declined-no-forward";
            DanielRuntime::Gpu::refuseOwned=refused;c.failConsumer=!refused;
            // Public Render permanently stops its context if Frame lets a runtime exception escape.
            bool returned=false;
            try {returned=c.Step();} catch(const std::runtime_error&) {c.stopped=true;}
            Require(!returned && !c.stopped,"knowably unsubmitted failure escaped to the permanent stop");
            Require(!c.frameSubmissionUnconfirmed && !c.heldBack && !c.f5Flow &&
                    !c.legacyFsr.submitted && c.queue->executes==0 && c.queue->signals==0,
                    "unsubmitted work retained an unproven submission or exposed F5 guides");
            Require(c.guideLease.discards==unsigned(refused) && c.guideLease.begins==unsigned(refused) &&
                    c.guideLease.finishes==0 && c.daniel->discards==1 &&
                    c.daniel->submitted==0 && detail.discards==1 &&
                    colour.discards==1 && layers.discards==1,
                    "unsubmitted Daniel, depth or image read claims were not retired");
            c.failConsumer=false;c.publicReceipt.cookie=0;
            c.Step();c.Step();
            Require(c.lastMfgEligible && c.queue->executes==2 && c.guideLease.finishes==2,
                    "a declined recording blocked subsequent F5 guide-only frames");
        }else if(test=="daniel-present-transfer"){
            DanielPresentTransfer();
        }else if(test=="foreign-gl-guide-reader"){
            GuideReadLease lease;Guides gl;Queue foreign;
            Require(Follow(c.device.Get(),c.queue.Get()),"original writer refused");
            c.Step({71,3});c.Step({71,3});ExportResource(&gl,&lease);
            Require(lease.Held() && gl.motion->recordedSource==71,"lease missing at export");
            if(Follow(c.device.Get(),&foreign))context->Step({72,1});
            Require(c.queue.Get()!=&foreign && gl.motion->recordedSource==71,"foreign F5 writer reached held image");
            lease.Release();
            Require(Follow(c.device.Get(),&foreign),"foreign writer still blocked after release");
            context->Step({72,1});
            Require(c.queue.Get()==&foreign && gl.motion->recordedSource==72,"foreign F5 writer did not resume");
        }else if(test=="record-stamp"){
            c.Step();const auto frame=c.f5Flow->observed;
            Require(c.guideLease.begins==1&&c.guideLease.finishes==1&&c.guideLease.fence==c.fence.Get()&&
                    c.guideLease.value==c.serial&&c.guideLease.result==0,"Guide lease missed the actual frame submission proof");
            Require(frame.source==DlssNr::LegacyFrame::SourceStamp{71,3}&&frame.epoch==c.guideEpoch&&
                    frame.serial==1&&frame.width==10&&frame.height==10,"Current source/epoch/submission/extent did not reach F5 Record");
        }else if(test=="signal-before-registration"){
            c.Step();Require(c.f5Flow->submissions==1&&c.f5Flow->target==c.serial,"Successful Context signal was not registered with F5");
        }else if(test=="completed-recovery"){
            c.Step();Require(!c.lastMfgEligible&&c.lastFlowValid,"Warmup stopped NR or admitted unmeasured MFG");
            c.Step();Require(c.lastMfgEligible&&c.lastGuideSafety.currentFrame&&c.lastGuideSafety.resetHistory,
                             "Two completed clean frames did not recover MFG with a reset");
        }else if(test=="unsafe-keeps-nr"){
            c.Step();c.Step();c.f5Flow->unsafe=true;c.Step();
            Require(c.lastFlowValid&&!c.lastMfgEligible&&!c.stopped,"Confidence rejection disabled NR or exported unsafe MFG");
        }else if(test=="unknown-keeps-nr"){
            c.Step();c.Step();c.f5Flow->unknown=true;c.Step();
            Require(c.lastFlowValid&&!c.lastMfgEligible&&!c.stopped,"Missing safety evidence disabled NR or enabled MFG");
        }else if(test=="current-cut"){
            c.Step();c.Step();c.f5Flow->cut=true;c.Step();
            Require(!c.lastMfgEligible&&c.lastReset&&c.lastGuideSafety.reason==LegacyGuideSafety::Reason::SceneCut,
                    "Current completed cut did not suppress interpolation");
        }else if(test=="pipelined-delayed"){
            c.Step();c.Step();const auto waits=c.waits;c.Step({71,3},true);
            Require(c.waits==waits,"Pipelined confidence added a blocking CPU wait");
            Require(!c.lastMfgEligible&&!c.lastGuideSafety.currentFrame&&c.lastGuideSafety.sampleSerial==2&&
                    c.lastGuideSafety.ageFrames==1,"Pipelined completed sample was mislabeled or lost");
        }else if(test=="pipelined-completed"){
            c.completePipelined=true;c.Step({71,3},true);c.Step({71,3},true);
            Guides guides;Require(ExportSwap(&guides),"completed exact pipelined pair did not resume");
            Require(guides.estimate.previous.renderFrameId<guides.estimate.current.renderFrameId &&
                    guides.estimate.confidence.identity==guides.estimate.current,"confidence or pair mislabelled");
        }else if(test=="native-pair-skips-f5"){
            c.Step();const auto count=c.f5Flow->recordCalls;c.usingNative=true;
            c.Step();Require(!c.lastUsesF5 && c.f5Flow->recordCalls==count && c.lastFlowValid,"validated native pair started F5");
        }else if(test=="cross-queue-present-cycle"){
            Queue next;c.Step();c.fenceStorage.completed=c.serial-1;
            const unsigned waits=c.waits;
            Require(!Follow(c.device.Get(),&next) && c.waits==waits && c.queue.Get()!=&next,
                    "switched queues or waited behind current Present");
            c.fenceStorage.completed=c.serial;
            Require(Follow(c.device.Get(),&next) && c.queue.Get()==&next,"completed original queue did not retire");
        }else if(test=="source-reset"){
            c.Step();c.Step();const auto before=c.guideEpoch;const auto oldDestroyed=destroyed;c.Step({72,1});
            Require(c.guideEpoch>before&&destroyed>oldDestroyed&&!c.lastMfgEligible&&c.lastFlowValid,
                    "A new logical source inherited optical-flow confidence/history");
        }else if(test=="generation-reset"){
            c.Step();c.Step();const auto before=c.guideEpoch;c.Step({71,4});
            Require(c.guideEpoch>before&&!c.lastMfgEligible,"A recreated source inherited confidence");
            Require(c.lastGuideSafety.temporalReason==FrameLifecycle::ResetReason::SwapchainGenerationChanged,
                    "missing explicit swapchain generation reset cause");
        }else if(test=="configuration-reset"){
            c.Step();c.Step();const auto before=c.guideEpoch;Config::Instance()->LegacyFlowStillHud.value=false;c.Step();
            Require(c.guideEpoch>before&&!c.lastMfgEligible,"Changed guide settings retained measured confidence");
            Require(c.lastGuideSafety.temporalReason==FrameLifecycle::ResetReason::UserRequest,
                    "changed estimator options lost explicit reset cause");
        }else if(test=="owned-bypass-deferred"){
            c.Step();auto* owner=c.f5Flow.get();c.BypassSource({71,3});
            Require(c.guideResetPending&&c.f5Flow.get()==owner,"Bypass did not defer guide reset until the owner fence");
            c.Step();Require(!c.lastMfgEligible&&!c.guideResetPending,"Returning source skipped deferred reset");
        }else if(test=="foreign-bypass"){
            c.Step();c.Step();const auto epoch=c.guideEpoch;c.BypassSource({99,1});c.Step();
            Require(c.guideEpoch==epoch&&c.lastMfgEligible,"Foreign bypass discarded the active source's guides");
        }else if(test=="refused-nr-keeps-guides"){
            c.Step();c.Step();const auto epoch=c.guideEpoch;c.RefuseNr(true);
            Require(!c.guideResetPending,"Guides-only/refused NR invalidated submitted flow");
            c.Step();Require(c.guideEpoch==epoch&&c.lastMfgEligible,"NR refusal forced optical-flow warmup");
        }else if(test=="unsubmitted-discard"){
            c.Step();auto* motion=c.motion.Get();const auto epoch=c.guideEpoch;
            {Context::GuideRecordingGuard work{c};}
            Require(!c.f5Flow&&c.guideEpoch>epoch&&!c.lastMfgEligible&&c.motion.Get()==motion,
                    "Unsubmitted guide work survived discard or dropped XeFG's resource lease");
        }else if(test=="possibly-submitted-retained"){
            c.Step();auto* owner=c.f5Flow.get();const auto epoch=c.guideEpoch;
            {Context::GuideRecordingGuard work{c};work.mayBeSubmitted=true;}
            Require(c.f5Flow.get()==owner&&c.guideEpoch==epoch,"Possibly submitted resources were destroyed without their fence");
        }else if(test=="submit-exception-retained"){
            for(bool provider:{false,true}){
                // An unconfirmed direct submission blocks any later attempt on that owner.
                Context attempt;
                attempt.Step();
                auto* owner=attempt.f5Flow.get();
                attempt.queueStorage.throwExecute=true;
                bool threw=false;try{attempt.AttemptSubmit(provider);}catch(const std::runtime_error&){threw=true;}
                Require(threw&&attempt.f5Flow.get()==owner,"Submission exception destroyed possibly in-flight guides");
                Require(attempt.guideLease.begins==2&&attempt.guideLease.finishes==1,
                        "Possibly submitted exception was not retained by the guide lease");
                Require(attempt.backend.idleUntracked==provider && attempt.queueStorage.refs==(provider ? 2u : 1u),
                        "Partial provider submission must retain its queue and mark unknown work");
            }
        }else if(test=="signal-failure"){
            c.queueStorage.fail=true;bool threw=false;try{c.Step();}catch(const std::runtime_error&){threw=true;}
            Require(threw&&c.f5Flow->submissions==0&&!c.lastMfgEligible,"Failed queue signal published confidence");
            Require(c.guideLease.begins==1&&c.guideLease.finishes==1&&c.guideLease.result<0,
                    "Failed frame signal was not delivered to the guide lease");
        }else if(test=="ffx-compatibility"){
            Config::Instance()->LegacyFlowEngine.value=0;c.Step();
            Require(!c.lastMfgEligible,"first picture without prior identity escaped");c.Step();
            Require(c.lastFlowValid&&c.lastMfgEligible&&!c.lastUsesF5,"Existing FidelityFX guide readiness was replaced by nonexistent F5 data");
            Require(c.lastGuideSafety.reason==LegacyGuideSafety::Reason::Unknown,"Unmeasured FidelityFX confidence was invented");
            c.ffiCut=true;c.Step();Require(!c.lastMfgEligible&&c.lastReset,"FidelityFX scene-cut fallback was not suppressed");
        }else if(test=="ffx-depth-transition"){
            Config::Instance()->LegacyFlowEngine.value=0;
            const DlssNr::LegacyFrame::SourceStamp src{71,3};
            auto prepare=[&](bool real){
                return c.PrepareCore(real ? &c.resourceStorage : nullptr,src);
            };
            c.FollowGuideSource(src);
            c.simulateFfxWarmup=true;
            for(int i=0;i<8;++i)
                Require(prepare(false).valid==(i>=6),"Initial FFX warmup lost its validity gate");
            const auto firstEpoch=c.guideEpoch;
            c.sceneReadbackPending=true;
            const auto real=prepare(true);
            Require(real.valid && c.flowFrames==9 && c.sceneReadbackPending && real.reset && c.guideEpoch>firstEpoch,
                    "Synthetic to real depth discarded color history or lost pending scene cut");
            Require(!prepare(true).reset,"Stable depth still requests reset");
            Config::Instance()->FGXeFGDepthInverted.value=true;
            Require(prepare(true).reset && c.flowFrames==11,"Depth convention discarded the color pair");
            Require(prepare(false).reset && c.flowFrames==12,"Lost depth discarded the color pair");
            c.ffiCut=true;
            Require(prepare(true).sceneCut,"A depth transition discarded cut evidence");
            c.FollowGuideSource({72,1});
            Require(!prepare(true).valid,"New source started with valid motion");
            Require(c.flowFrames==1,"A new source reused another source's color history");
            Config::Instance()->LegacyFlowEngine.value=1;
            prepare(true);
            Config::Instance()->LegacyFlowEngine.value=0;
            Require(!prepare(true).valid,"Returning FFX skipped its warm-up");
            Require(c.flowFrames==1,"Re-entering FFX reused a nonconsecutive color pair");
        }else if(test=="both-export-gates"){
            c.Step();c.Step();c.lastFlowValid=true;c.lastMfgEligible=false;Guides a,b;
            Require(!ExportSwap(&a) && a.stage==GuideStage::LowConfidence,"Swap path reported unsafe guides ready");ExportResource(&b);
            Require(a.motion&&b.motion&&a.depth&&b.depth&&a.lowConfidence&&b.lowConfidence,
                    "Unsafe guides must remain marked low confidence; swap must not claim readiness");
            c.lastMfgEligible=true;
            Require(ExportSwap(&a),"Swap path refused admitted guides");ExportResource(&b);
            Require(a.motion&&b.motion,"Admitted guides were not exported");
        }else if(test=="enqueue-rejected-guides-covered"){
            c.Step();c.Step();auto* owner=c.f5Flow.get();auto* motion=c.motion.Get();
            const auto submissions=owner->submissions;const auto epoch=c.guideEpoch;
            c.backend.enqueueAccepted=false;c.Step({71,3},false,true);
            Require(c.f5Flow.get()==owner&&owner->submissions==submissions+1&&!c.guideResetPending&&!c.stopped,
                    "Executed producer/consumer guide lists lost their covering signal after NR enqueue refusal");
            Require(c.lastFlowValid&&c.lastMfgEligible&&c.lastGuideSafety.currentFrame,
                    "NR refusal discarded independently submitted safe guides");
            c.backend.enqueueAccepted=true;c.Step();
            Require(c.guideEpoch==epoch&&c.lastMfgEligible&&c.motion.Get()==motion,
                    "NR refusal reset safe guide history or dropped the resource lease");
        }else if(test=="export-source-identity"){
            c.Step();c.Step();c.frameToken.source=71;c.frameToken.generation=3;
            c.currentCut={c.submittedGuideFrame.source,c.submittedGuideFrame.epoch,c.submittedGuideFrame.serial};
            Guides matching;Require(ExportSwap(&matching),"Matching submitted guides were refused");
            Require(matching.submittedFrame.source==DlssNr::LegacyFrame::SourceStamp{71,3}&&
                    matching.submittedFrame.serial==c.serial&&matching.submittedFrame.epoch==c.guideEpoch&&
                    matching.cut.source==c.currentCut.source&&matching.cut.submitSerial==c.serial&&
                    matching.cut.guideEpoch==c.guideEpoch,
                    "Export changed current source, generation, epoch, or covering serial");
            for(unsigned mode=0;mode<3;++mode){
                c.frameToken.source=71;c.frameToken.generation=3;c.guideSource={71,3};
                if(mode==0)c.frameToken.source=72;
                if(mode==1)c.frameToken.generation=4;
                if(mode==2)c.guideSource={72,3};
                Guides rejected;ExportSwap(&rejected);
                Require(!LegacyGuideSafety::Valid(rejected.submittedFrame)&&!rejected.cut.submitSerial,
                        "Foreign source/generation inherited a submitted guide stamp or cut");
            }
        }else if(test=="wrong-guide-identity-recovery"){
            c.Step();c.Step();
            for(unsigned mode=0;mode<9;++mode){
                c.Step();
                if(mode==0)c.frameToken.source++;
                if(mode==1)c.frameToken.generation++;
                if(mode==2)c.frameToken.owner++;
                if(mode==3)c.submittedGuideFrame.serial--;
                if(mode==4)c.submittedGuideFrame.epoch++;
                if(mode==5)c.submittedGuideFrame.width++;
                if(mode==6)c.guideSource.identity++;
                c.lastMfgEligible=mode%2;
                Guides rejected;
                Require(!ExportSwap(&rejected,false,mode==7?0:mode==8?2:1) && !rejected.motion && !rejected.depth &&
                        !rejected.lowConfidence && !rejected.submittedFrame.serial && rejected.stage==GuideStage::StampMismatch,"stale or foreign textures admitted");
            }
            c.Step();c.Step();Guides recovered;
            Require(ExportSwap(&recovered) && recovered.motion && recovered.depth &&
                    recovered.submittedFrame.serial==c.serial && recovered.stage==GuideStage::Ready,"current frame did not recover");
        }else if(test=="frame-guide-stage"){
            using O=Lemmylevni::NrContinuity::Outcome;
            using S=GuideStage;
            using Lemmylevni::Telemetry::FrameGuideStage;
            for(auto [outcome,stage] : {std::pair{O::QueueBusy,S::QueueBusy},{O::Timeout,S::Timeout},
                    {O::Stopped,S::Stopped},{O::UnsupportedFormat,S::UnsupportedInput},{O::Resize,S::Resize},
                    {O::ConsumerFailed,S::Recording},{O::SubmissionFailed,S::Submission},
                    {O::SubmittedUnknown,S::NoFlow}}) {
                Require(FrameGuideStage(outcome,false,false,S::Submission)==stage, "misclassified frame exit");
            }
            Require(FrameGuideStage(O::Timeout,false,true,S::Submission)==S::Timeout, "old uncertain submit replaced timeout");
            Require(FrameGuideStage(O::SubmittedReal,true,true,S::Submission)==S::Submission &&
                    FrameGuideStage(O::SubmittedReal,true,true,S::Signal)==S::Signal &&
                    FrameGuideStage(O::Off,true,false,S::Submission)==S::Recording, "misclassified recording or submission exception");
        }else if(test=="scene-cut-and-missing-resources"){
            Config::Instance()->LegacyFlowEngine.value=0;
            c.Step();c.ffiCut=true;c.Step();Guides cut;
            Require(!ExportSwap(&cut) && cut.lowConfidence && cut.motion && cut.depth && cut.bridgeReset && cut.stage==GuideStage::SceneCut,
                    "current scene cut lost valid reset guides");
            c.ffiCut=false;c.Step();c.motion.Reset();Guides missing;
            Require(!ExportSwap(&missing) && !missing.motion && !missing.depth && !missing.lowConfidence && missing.stage==GuideStage::MissingTextures && !missing.preparedMotion && missing.preparedDepth,
                    "missing motion admitted partial guide pair");
        }else if(test=="upscaled-guide-resources"){
            c.Step();c.Step();c.postSerial=c.serial;Guides regular,upscaled;
            Require(ExportSwap(&regular,false)&&ExportSwap(&upscaled,true),"Ready guides were refused");
            Require(regular.motion.Get()==c.motion.Get()&&regular.depth.Get()==c.depth.Get()&&
                    regular.width==c.width&&regular.height==c.height,"Regular export changed owner resources or extent");
            Require(upscaled.motion.Get()==c.legacyFsr.FullMotion()&&upscaled.depth.Get()==c.legacyFsr.FullDepth()&&
                    upscaled.motion.Get()!=regular.motion.Get()&&upscaled.depth.Get()!=regular.depth.Get()&&
                    upscaled.width==c.postWidth&&upscaled.height==c.postHeight,
                    "NR-first export used unscaled or foreign guide resources/extent");
            Require(c.legacyFsr.finishes==2&&c.legacyFsr.submitted,"FSR finish lost the proven producer/consumer submission");
        }else if(test=="native-guide-export"){
            c.Step();c.Step();c.width=639;c.height=359;c.submittedGuideFrame.width=c.lastGuideFrame.width=639;c.submittedGuideFrame.height=c.lastGuideFrame.height=359;c.postWidth=1920;c.postHeight=1080;c.postNativeGuides=true;
            Guides low;Require(ExportSwap(&low,true),"Native guides refused");
            Require(low.motion.Get()==c.motion.Get()&&low.depth.Get()==c.depth.Get()&&low.width==639&&low.height==359&&
                    low.outputWidth==1920&&low.outputHeight==1080&&low.nativeGuideLayout,"Native export changed identity or guide/display dimensions");
            Guides full;ExportResource(&full);Require(full.outputWidth==639&&full.outputHeight==359&&!full.nativeGuideLayout,"Resource export did not retain full default dimensions");
        }else if(test=="guide-layout-reset"){
            c.Step();c.Step();c.lastBridgeReset=false;c.lastReset=false;const auto epoch=c.guideEpoch;const auto generation=c.sourceDetailGeneration;
            Guides g;ExportSwap(&g,true);Require(!g.bridgeReset,"Initial layout manufactured reset");
            c.postNativeGuides=true;g={};ExportSwap(&g,true);Require(g.bridgeReset&&g.reset,"Switch to native layout missed reset on a supported presenter");
            g={};ExportSwap(&g,true);Require(!g.bridgeReset,"Stable native layout repeated reset");
            c.postWidth=21;g={};ExportSwap(&g,true);Require(g.bridgeReset,"Output dimension transition missed reset");
            g={};ExportSwap(&g,true);Require(!g.bridgeReset,"Stable output repeated reset");
            c.postNativeGuides=false;g={};ExportSwap(&g,true);Require(g.bridgeReset,"Return to full guides missed reset");
            Require(c.guideEpoch==epoch&&c.sourceDetailGeneration==generation,"Layout transition reset NR or guide producer epoch");
        }else if(test=="signal-fence-identity"){
            c.Step();Require(c.queueStorage.lastSignalFence==c.fence.Get()&&
                    c.f5Flow->submittedFence==c.fence.Get()&&
                    c.queueStorage.lastSignalValue==c.f5Flow->target&&c.f5Flow->target==c.serial,
                    "Guide registration used a different fence or signal value from the owner queue");
            LegacyGuideSafety::Gate gate;auto sample=c.f5Flow->sample;Fence foreign;
            const auto ownerId=reinterpret_cast<std::uintptr_t>(c.fence.Get());
            const auto foreignId=reinterpret_cast<std::uintptr_t>(&foreign);
            Require(!gate.Publish(sample,{ownerId,c.serial},{foreignId,c.serial}),
                    "A matching value on a foreign fence was accepted as completion");
            Require(!gate.Publish(sample,{ownerId,c.serial+1},{ownerId,c.serial+1}),
                    "A different signal value was accepted for this source result");
            Require(gate.Publish(sample,{ownerId,c.serial},{ownerId,c.serial}),
                    "Exact owner fence and source-result serial were refused");
        }else if(test=="observed-clock"){
            c.Step();c.Step();
#ifdef HAS_GUIDE_OBSERVED_TICK
            Require(guideSafetyReport.observedTick==700&&guideSafetyReport.mfgEligible,"Evaluated CPU safety report lacks its own observation time");
            currentTick=810;c.Step();Require(guideSafetyReport.observedTick==810,"New evaluation reused an old observation time");
            c.BypassSource({71,3});Require(guideSafetyReport.observedTick==0&&!guideSafetyReport.mfgEligible,"Bypassed state retained a valid observation time");
#else
            Require(false,"Safety snapshot has no observation timestamp");
#endif
        }else throw std::runtime_error("Unknown case");
        std::cout<<test<<": passed (actual Context sections, modeled GPU boundaries)\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
