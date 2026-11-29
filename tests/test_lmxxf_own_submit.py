"""Execute the production own-list submit body with explicit CPU queue/SDK seams.

No Windows device, GPU submission or neural execution is performed here.
The returned bool means SDK EnqueueHip accepted this pending job, not GPU work.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def function(source, marker):
    at=source.index(marker)
    start=source.rfind('\n',0,at)+1
    brace=source.index('{',at)
    depth=0
    for token in re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[{}]',source[brace:],re.S):
        if token.group()=='{':depth+=1
        elif token.group()=='}':
            depth-=1
            if depth==0:return source[start:brace+token.end()]
    raise ValueError('Unterminated production submit body')


def idle_queue_tracking(source, header):
    """Use the real per-owner fields and retain/release logic in Present's CPU fixtures."""
    fields = header[header.index('    std::atomic<bool> idleUntracked'):header.index('    void TrackIdleQueue(')]
    methods = [function(source, 'void LmxxfBackend::' + name + '(').replace('LmxxfBackend::', '', 1)
               for name in ('TrackIdleQueue', 'ClearIdleQueues')]
    return fields + '\n'.join(methods)


FIXTURE=r'''
#include "OptiScaler/diagnostics/FaultEvidenceOperations.h"
#ifdef HF6_RECORD_SIGNAL_TEST
#include "tests/fault_evidence/boundary_observer.h"
#endif
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include "OptiScaler/dlssnr/amd/PreSrSubmissionState.h"
#include <functional>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>
constexpr int LMXXF_NR_OK=0,LMXXF_NR_FAILED=-1;
using UINT=unsigned;
std::vector<std::string> events;
unsigned invalidations=0;
void InvalidateFastInfo(unsigned){++invalidations;}
struct ID3D12CommandList{const char* name;};
struct ID3D12Fence{bool fail=false;std::uint64_t value=0;};
#define SUCCEEDED(x) ((x)>=0)
struct ID3D12CommandQueue{
    int Signal(ID3D12Fence* fence,std::uint64_t value){
        events.emplace_back("snapshot-signal");
        if(fence->fail)return -1;
        fence->value=value;return 0;
    }
    unsigned executions=0;
    void ExecuteCommandLists(UINT count,ID3D12CommandList* const* lists){
        ++executions;
        if(count!=1||!lists||!lists[0])throw std::runtime_error("invalid list reached queue");
        events.emplace_back(lists[0]->name);
    }
};
#ifdef HF6_RECORD_SIGNAL_TEST
namespace FE=FixtureEvidence::FE;
std::vector<FE::Record> signals;
void ObserveSignal(FE::Adapter::Call& call) noexcept {
    FixtureEvidence::Dispatch(call);
    if(call.action!=FE::Adapter::Action::End)return;
    FE::SlotView row{};
    FE::Wire::Read(FixtureEvidence::mapping.live[call.span.slot],row);
    if(row.committed && (unsigned(row.record.site)==33 || unsigned(row.record.site)==107))signals.push_back(row.record);
}
template<class T>struct Borrowed {T* ptr;T* Get()const{return ptr;}};
int PresentSignal(ID3D12CommandQueue* q,ID3D12Fence* f){
    Borrowed<ID3D12CommandQueue> queue{q};Borrowed<ID3D12Fence> postFence{f};
    uint64_t postSerial=41;int result=-2;
    auto Check=[&](int rc){result=rc;};
    // @@PRESENT_SIGNAL@@
    return result;
}
#endif
namespace DlssNr::Submission {void Raw(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists){q->ExecuteCommandLists(n,lists);}inline auto g_rawExecuteCommandLists=&Raw;}
namespace LmxxfCut {struct Counters{std::atomic<unsigned> enqueueCalls{0};};inline Counters& Pending(){static Counters c;return c;}}
int sdkResult=LMXXF_NR_OK;
unsigned enqueues=0,retires=0,cancels=0;
void* expectedSession=reinterpret_cast<void*>(1);
void* expectedJob=reinterpret_cast<void*>(2);
int Enqueue(void* session,void* job,ID3D12CommandQueue*){
    if(session!=expectedSession||job!=expectedJob)throw std::runtime_error("wrong SDK job");
    ++enqueues;events.emplace_back("enqueue");return sdkResult;
}
int Retire(void* session,void* job){
    if(session!=expectedSession||job!=expectedJob)throw std::runtime_error("wrong retire job");
    ++retires;events.emplace_back("retire");return LMXXF_NR_OK;
}
int Cancel(void* session,void* job){
    if(session!=expectedSession||job!=expectedJob)throw std::runtime_error("wrong cancel job");
    ++cancels;events.emplace_back("cancel");return LMXXF_NR_OK;
}
int Error(char* out,uint32_t){std::strcpy(out,"fixture enqueue refused");return LMXXF_NR_OK;}
static uint32_t features=MOCHIZUKI_NR_FEATURE_OBSERVED_WORK;
static uint32_t infoBytes=sizeof(MochizukiNrInfo);
static uint32_t Features(){return features;}
static int GetInfo(void*,MochizukiNrInfo* p){p->struct_size=infoBytes;p->fast_real_passes=1;return LMXXF_NR_OK;}
struct Api{decltype(&Features) getFeatures=Features;decltype(&GetInfo) getInfo=GetInfo;struct Table{
    int(*EnqueueHip)(void*,void*,ID3D12CommandQueue*)=Enqueue;
    int(*Retire)(void*,void*)=::Retire;
    int(*CancelUnsubmitted)(void*,void*)=Cancel;
    int(*GetLastError)(char*,uint32_t)=Error;
}table;};
struct LmxxfBackend{
    bool idleUntracked=false; ID3D12CommandQueue* tracked=nullptr;
    void TrackIdleQueue(ID3D12CommandQueue* q){tracked=q;}
    struct GuideBoundary{unsigned began=0,signaled=0;bool beforeExecute=false,afterProducer=false;ID3D12CommandList* key=nullptr;
        void Submitting(unsigned,ID3D12CommandList* const* lists){++began;beforeExecute=events.empty();key=lists[0];}
        void Submitted(ID3D12CommandQueue*,unsigned,ID3D12CommandList* const*){++signaled;afterProducer=events==std::vector<std::string>{"producer"};}};GuideBoundary* guides=nullptr;
    std::mutex jobMutex;
    Api apiStorage;Api* api=&apiStorage;
    void* session=expectedSession;
    struct Pending{void* job=nullptr;ID3D12CommandList* cmd=nullptr;bool producerSubmitted=false;LmvEvidence::Correlation evidence{};}pendingJobInfo;
    std::atomic<ID3D12CommandList*> pendingList{nullptr};
    std::string status;
    struct Capture {void Fail(const char*){} bool Active(){return false;} template<class F>void Attempt(F f){f();} void Submitted(ID3D12CommandQueue*,MochizukiNrInfo&,bool){}}; Capture* capture=nullptr;
    // @@TYPES@@
    void SetStatus(const char* text){status=text;}
    // @@DECLARATION@@
    bool SubmitGameLists(ID3D12CommandList*,ID3D12CommandQueue*,ID3D12CommandList*,ID3D12CommandList*,bool,const std::function<bool(const MochizukiNrInfo*)>&);
};
// @@PRODUCTION@@
// @@GAME@@
template<class Backend>bool Invoke(Backend& b,ID3D12CommandQueue* q,ID3D12CommandList* p,ID3D12CommandList* c){
    // The pre-fix void boundary can run for a behavioral RED; it supplies no
    // positive SDK acceptance evidence and therefore cannot satisfy success.
    if constexpr(std::is_void_v<decltype(b.SubmitOwnLists(q,p,c))>){b.SubmitOwnLists(q,p,c);return false;}
    else return b.SubmitOwnLists(q,p,c);
}
void check(bool condition,const char* reason){if(!condition)throw std::runtime_error(reason);}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    const std::string name=argv[1];
    LmxxfBackend backend;ID3D12CommandQueue queue;
    ID3D12CommandList producer{"producer"},consumer{"consumer"};
    backend.pendingJobInfo={expectedJob,&consumer};
    auto* q=&queue;auto* p=&producer;auto* c=&consumer;
    if(name=="no-pending")backend.pendingJobInfo={};
    if(name=="enqueue-failure"||name=="enqueue-failure-no-error-export")sdkResult=LMXXF_NR_FAILED;
    if(name=="enqueue-failure-no-error-export")backend.api->table.GetLastError=nullptr;
    if(name=="null-queue")q=nullptr;
    if(name=="null-producer")p=nullptr;
    if(name=="null-consumer")c=nullptr;
    if(name=="missing-session")backend.session=nullptr;
    if(name=="missing-enqueue")backend.api->table.EnqueueHip=nullptr;
    if(name=="missing-retire")backend.api->table.Retire=nullptr;
    try{
        if(name=="game-guide-success"||name=="game-guide-refusal"||name=="game-guide-invalid"){
            LmxxfBackend::GuideBoundary guide;backend.guides=&guide;ID3D12CommandList game{"game"};backend.pendingJobInfo.cmd=&game;
            if(name=="game-guide-refusal")sdkResult=LMXXF_NR_FAILED;
            backend.SubmitGameLists(&game,q,p,c,name!="game-guide-invalid",[](const MochizukiNrInfo*){return true;});
            if(name=="game-guide-invalid")check(guide.began==0&&guide.signaled==0&&events==std::vector<std::string>{"cancel"},"invalid game producer reached guide submission");
            else check(guide.began==1&&guide.signaled==1&&guide.beforeExecute&&guide.afterProducer&&guide.key==&game&&backend.pendingJobInfo.producerSubmitted,
                       "game guide fence must cover actual private producer under logical game identity");
            return 0;
        }
        if(name=="snapshot-signal-success" || name=="snapshot-signal-failure"){
            LmxxfBackend::OwnSubmission outcome{};ID3D12Fence fence;fence.fail=name=="snapshot-signal-failure";
#ifdef HF6_RECORD_SIGNAL_TEST
            FixtureEvidence::Install();FE::Adapter::dispatch.store(ObserveSignal);
#endif
            check(backend.SubmitOwnLists(q,p,c,nullptr,nullptr,{},&outcome,&fence,42),"early signal changed valid NR enqueue");
            check(events==std::vector<std::string>{"producer","snapshot-signal","enqueue","consumer","retire"},"early signal did not follow producer before enqueue");
            check(outcome.producerExecuted && outcome.consumerExecuted && outcome.producerSignaled==!fence.fail &&
                  fence.value==(fence.fail?0:42),"failed signal reported readiness or changed owner submission");
#ifdef HF6_RECORD_SIGNAL_TEST
            check(PresentSignal(q,&fence)==(fence.fail?-1:0),"present signal changed the native result");
            check(signals.size()==2 && unsigned(signals[0].site)==107 && unsigned(signals[1].site)==33,
                  "native signals were attributed to the wrong producer");
            for(const auto& r:signals)check(r.domain==FE::ResultDomain::HResult && r.raw==(fence.fail?UINT32_MAX:0) &&
                r.outcome==(fence.fail?FE::Outcome::Failed:FE::Outcome::Returned) && r.details.expected==42 &&
                r.details.object==reinterpret_cast<uintptr_t>(&fence),"wrong fence signal evidence");
#endif
            return 0;
        }
        if(name=="guide-submission-order"||name=="guide-enqueue-refusal"){
            LmxxfBackend::GuideBoundary guide;backend.guides=&guide;
            if(name=="guide-enqueue-refusal")sdkResult=LMXXF_NR_FAILED;
            Invoke(backend,q,p,c);
            check(guide.began==1&&guide.signaled==1&&guide.beforeExecute&&guide.afterProducer,
                  "guide lifetime must be armed before producer Execute and signaled before provider admission");
            return 0;
        }
        if(name=="consumer-throw"){
            LmxxfBackend::OwnSubmission outcome{};
            try { backend.SubmitOwnLists(q,p,c,nullptr,nullptr,[](const MochizukiNrInfo*)->bool{throw std::runtime_error("finish");},&outcome); check(false,"finish must throw"); }
            catch(const std::runtime_error&){}
            check(outcome.producerExecuted&&!outcome.consumerExecuted,"partial outcome did not preserve consumer boundary");
            check(events==std::vector<std::string>{"producer","enqueue","retire"},"throw did not retire or executed consumer");
            return 0;
        }
        if(name=="missing-capability"||name=="planned-only"||name=="pre-timing-info"||
           name=="timing-info"||name=="short-info"){
            if(name=="missing-capability")backend.api->getFeatures=nullptr;
            if(name=="planned-only")features=MOCHIZUKI_NR_FEATURE_ANY_QUEUE;
            if(name=="pre-timing-info"||name=="planned-only")infoBytes=624;
            if(name=="short-info")infoBytes=616;
            bool sawProof=false;
            auto finish=[&](const MochizukiNrInfo* proof){sawProof=proof!=nullptr;return false;};
            check(backend.SubmitOwnLists(q,p,c,nullptr,nullptr,finish),"enqueue acceptance changed");
            check(sawProof==(name=="pre-timing-info"||name=="timing-info"),
                  "observed-work proof must preserve the published 624-byte prefix and require the capability");
            check(events==std::vector<std::string>{"producer","enqueue","consumer","retire"},"submission fallback/order changed");
            return 0;
        }
        const bool accepted=Invoke(backend,q,p,c);
        check(!backend.pendingJobInfo.job&&!backend.pendingJobInfo.cmd&&!backend.pendingList.load(),"pending job survives completed/cancelled own-list operation");
        if(name=="success"){
            check(accepted,"SDK EnqueueHip success was not reported");
            check(events==std::vector<std::string>{"producer","enqueue","consumer","retire"},"successful submit order changed");
            check(enqueues==1&&retires==1&&!cancels,"success job lifecycle changed");
            check(backend.tracked==q,"actual submitted queue was not retained for idle completion");
        }else if(name=="no-pending"){
            check(!accepted,"no pending job reported SDK acceptance");
            check(events==std::vector<std::string>{"producer","consumer"},"no-job fallback lists did not execute");
            check(!enqueues&&!retires&&!cancels,"no job called SDK lifecycle");
        }else if(name=="enqueue-failure"||name=="enqueue-failure-no-error-export"){
            check(!accepted,"failed EnqueueHip reported success");
            check(events==std::vector<std::string>{"producer","enqueue","consumer","retire"},"failed enqueue lost ordered fallback or Retire");
            check(enqueues==1&&retires==1&&!cancels&&invalidations,"failed enqueue lifecycle/diagnostic changed");
        }else{
            check(!accepted&&!queue.executions&&!enqueues&&!retires,"invalid input reached queue or claimed submission");
            check(cancels==(backend.session?1u:0u),"unsubmitted pending job not cancelled exactly once");
            check(invalidations,"cancelled job left cached submission success");
        }
        std::cout<<"PASS "<<name<<" (SDK acceptance only; no GPU execution)\n";
    }catch(const std::exception& e){std::cerr<<"FAIL "<<name<<": "<<e.what()<<'\n';return 1;}
    return 0;
}
'''

CASES=('snapshot-signal-success','snapshot-signal-failure','game-guide-success','game-guide-refusal','game-guide-invalid','guide-submission-order','guide-enqueue-refusal','consumer-throw','missing-capability','planned-only','pre-timing-info','timing-info','short-info','success','no-pending','enqueue-failure','enqueue-failure-no-error-export',
       'null-queue','null-producer','null-consumer','missing-session','missing-enqueue','missing-retire')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();root=Path(__file__).resolve().parents[1]
    args.out.mkdir(parents=True,exist_ok=True)
    cpp=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    production=function(cpp,'LmxxfBackend::SubmitOwnLists(')
    types='\n'.join(re.search(pattern,header).group() for pattern in [r'using BeforeOwnConsumer = [^;]+;',r'struct OwnSubmission \{[^}]+\};',r'using FinishOwnConsumer = [^;]+;'])
    declaration=re.search(r'(?:bool|void) SubmitOwnLists\([^;]+;',header).group()
    present=(root/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    post_signal,=(line.strip() for line in present.splitlines() if 'Check(GuideProgress::Call(GuideDetail::PostSignal,' in line)
    unit=args.out/'own-submit.cpp';unit.write_text(FIXTURE.replace('// @@PRESENT_SIGNAL@@',post_signal).replace('// @@TYPES@@',types).replace('// @@DECLARATION@@',declaration).replace('// @@PRODUCTION@@',production).replace('// @@GAME@@',function(cpp,'LmxxfBackend::SubmitGameLists(')))
    rows=[]
    for variant,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
        binary=args.out/('own-submit-'+variant)
        command=['g++','-DHF6_RECORD_SIGNAL_TEST','-include',str(root/'tests/host_progress_boundary_stub.h'),'-std=c++20','-Wall','-Wextra','-Werror','-pthread','-I'+str(root),'-I'+str(root/'OptiScaler'),*flags,str(unit),'-o',str(binary)]
        built=subprocess.run(command,capture_output=True,text=True)
        (args.out/(variant+'-compile.log')).write_text(built.stdout+built.stderr)
        row={'variant':variant,'command':command,'compile_exit':built.returncode,'cases':[]}
        if not built.returncode:
            for case in CASES:
                run=subprocess.run([str(binary),case],capture_output=True,text=True)
                (args.out/(variant+'-'+case+'.log')).write_text(run.stdout+run.stderr)
                row['cases'].append({'case':case,'exit_code':run.returncode})
                print(variant,case,run.returncode,flush=True)
        else:print(built.stderr)
        rows.append(row)
    report={'passed':all(r['compile_exit']==0 and len(r['cases'])==len(CASES) and all(c['exit_code']==0 for c in r['cases']) for r in rows),
            'windows_executed':False,'gpu_executed':False,'scope':'Production own-list submission body; queue and SDK boundaries are CPU fixtures.',
            'production_sha256':hashlib.sha256(production.encode()).hexdigest(),'results':rows}
    (args.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
