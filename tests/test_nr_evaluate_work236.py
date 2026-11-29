#!/usr/bin/env python3
"""Execute production BetweenThunk on CPU with opaque COM queue/list identities."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
from test_lmxxf_own_submit import function
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
path=root/'OptiScaler/dlssnr/backend/LmxxfEvaluateCut.h';production=path.read_text()
bridge=root/'OptiScaler/dlssnr/amd/AmdBridge.cpp';bridge_text=bridge.read_text()
retained=root/'OptiScaler/dlssnr/amd/RetainedQueue.h'
holder=function(bridge_text,'class ConfirmedQueueHolder')+';\nstatic ConfirmedQueueHolder s_confirmedRenderQueue;'
signature='void ObserveDanielNativeQueue('
observation=(function(bridge_text,signature) if signature in bridge_text else
             'void ObserveDanielNativeQueue(ID3D12CommandQueue*, uint64_t, uint64_t) {}')
body=production[production.index('namespace DlssNr::Backend::LmxxfCut'):production.index('// QI for ILogicalCommandList')]
setter=production[production.index('inline void SetPendingEnqueue('):production.index('struct EnqueueDiagnostic')]
fixture=r'''
#include "diagnostics/FaultEvidenceOperations.h"
#include "fault_evidence/boundary_observer.h"
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <mutex>
#include <unordered_map>
#include <utility>
#include "dlssnr/amd/RetainedQueue.h"
using UINT=unsigned;
constexpr int IID_IUnknown=0;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0;
constexpr int D3D12_COMMAND_LIST_TYPE_COMPUTE=2;
constexpr bool FAILED(int result) {return result<0;}
struct IUnknown { void Release() {} };
struct ID3D12CommandList {};
struct ID3D12CommandQueue {
 IUnknown* identity;
 IUnknown* device=nullptr;
 int type=D3D12_COMMAND_LIST_TYPE_DIRECT;
 unsigned retained=0, deviceQueries=0, identityQueries=0;
 struct Desc {int Type;};
 Desc GetDesc() const {return {type};}
 int GetDevice(int,IUnknown** out) {++deviceQueries;*out=device;return device?0:-1;}
 void QueryInterface(int,void** out) {++identityQueries;*out=identity;}
 void AddRef(){++retained;}
 void Release(){}
};
template<class T> struct ComPtr {
 T* address=nullptr;
 T** operator&() {return &address;}
 T* Get() const {return address;}
};
namespace Microsoft::WRL {using ::ComPtr;}
#define IID_PPV_ARGS(pointer) IID_IUnknown,(pointer)
#define LOG_INFO(...) ((void)0)
namespace DlssNr::Backend {enum class Kind {Mochizuki,Off,Daniel};}
struct {DlssNr::Backend::Kind kind=DlssNr::Backend::Kind::Daniel;
        DlssNr::Backend::Kind Active() const {return kind;}} nrOwner;
[[maybe_unused]] uint64_t preSrEpoch=4,danielQueueObservationSerial=0;
[[maybe_unused]] IUnknown* backendDevice=nullptr;
'''
tests=r'''
static void Check(bool ok,const char* why) {if(!ok){std::fprintf(stderr,"%s\n",why);std::exit(1);}}
template<class Observer>
bool ArmObserved(ID3D12CommandList* list,ID3D12CommandQueue* expected,
                 std::function<void(ID3D12CommandQueue*)> submit,Observer rejected)
{
 using namespace DlssNr::Backend::LmxxfCut;
 if constexpr (requires {SetPendingWork(list,expected,submit,rejected);})
   return SetPendingWork(list,expected,std::move(submit),std::move(rejected));
 else
   return SetPendingWork(list,expected,std::move(submit));
}
void CheckDanielQueueRecovery()
{
 using namespace DlssNr::Backend::LmxxfCut;
 IUnknown oldIdentity,replacementIdentity,foreignIdentity,computeIdentity,device,otherDevice;
 ID3D12CommandQueue original{&oldIdentity,&device},replacement{&replacementIdentity,&device},
   foreign{&foreignIdentity,&otherDevice},compute{&computeIdentity,&device,D3D12_COMMAND_LIST_TYPE_COMPUTE};
 ID3D12CommandList first,second,late,unrelated;
 backendDevice=&device;
 s_confirmedRenderQueue.Set(&original);
 int dispatched=0;
 auto arm=[&](ID3D12CommandList* list,ID3D12CommandQueue* expected,uint64_t epoch,uint64_t serial){
   return ArmObserved(list,expected,[&,epoch,serial](ID3D12CommandQueue* queue){
     ObserveDanielNativeQueue(queue,epoch,serial);
     ++dispatched;
   },[=](ID3D12CommandQueue* queue){ObserveDanielNativeQueue(queue,epoch,serial);});
 };
 Check(arm(&first,&original,4,10),"could not arm the first Daniel submission");
 BetweenThunk(&replacement,&unrelated,nullptr);
 Check(s_confirmedRenderQueue.Holds(&original)&&dispatched==0,"unrelated list changed the Daniel queue");
 BetweenThunk(&replacement,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement),"exact same-device Daniel submission did not publish its replacement DIRECT queue");
 BetweenThunk(&original,&first,nullptr);
 Check(dispatched==0,"mismatched frame dispatched or ran again");
 Check(arm(&second,s_confirmedRenderQueue.Borrow().Get(),4,12),"could not arm the next Daniel submission");
 const auto additions=replacement.retained,devices=replacement.deviceQueries,identities=replacement.identityQueries;
 BetweenThunk(&replacement,&second,nullptr);
 Check(dispatched==1,"next frame did not dispatch after learning the replacement queue");
 Check(replacement.retained==additions&&replacement.deviceQueries==devices&&replacement.identityQueries==identities,
       "steady queue observation performed unnecessary COM retention or queries");
 Check(arm(&first,&replacement,4,11),"could not arm a late list");
 BetweenThunk(&original,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement),"older submission overwrote newer queue proof");
 Check(arm(&first,&replacement,3,13),"could not arm a previous-epoch list");
 BetweenThunk(&original,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement),"previous-epoch list changed the Daniel queue");
 Check(arm(&first,&replacement,4,14),"could not arm foreign submission test");
 BetweenThunk(&foreign,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement),"queue on another device displaced Daniel's queue");
 Check(arm(&first,&replacement,4,15),"could not arm compute submission test");
 BetweenThunk(&compute,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement),"compute queue displaced Daniel's DIRECT queue");
 Check(arm(&first,&replacement,4,16)&&arm(&second,&replacement,4,17)&&arm(&late,&replacement,4,15),
       "could not arm in-flight recordings for the original queue hint");
 BetweenThunk(&original,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&original)&&dispatched==1,"first mismatch did not publish a replacement hint");
 BetweenThunk(&replacement,&second,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement)&&dispatched==2,
       "newer matching Daniel submission left the earlier mismatched queue as the hint");
 BetweenThunk(&original,&late,nullptr);
 BetweenThunk(&original,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement)&&dispatched==2,
       "older mismatch or replay overwrote the latest matching submission's queue");
 nrOwner.kind=DlssNr::Backend::Kind::Mochizuki;
 Check(arm(&first,&replacement,4,18),"could not arm retired engine test");
 BetweenThunk(&original,&first,nullptr);
 Check(s_confirmedRenderQueue.Holds(&replacement)&&dispatched==2,"retired Daniel engine displaced the active engine's queue");
 s_confirmedRenderQueue.Clear();
}
int main(){using namespace DlssNr::Backend::LmxxfCut;
 CheckDanielQueueRecovery();
 IUnknown a,b;ID3D12CommandQueue q{&a},alias{&a},foreign{&b};ID3D12CommandList one,two;
 int hits=0;
 auto arm=[&](ID3D12CommandList* list){SetPendingWork(list,&q,
   [&](ID3D12CommandQueue*){++hits;});};
 arm(&one);BetweenThunk(&q,&two,nullptr);Check(hits==0,"foreign list consumed callback");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"public callback without HIP tuple did not run");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"replayed public callback ran twice");
 arm(&one);BetweenThunk(&foreign,&one,nullptr);Check(hits==1,"foreign queue ran callback");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"foreign queue rejection left executable callback");
 arm(&one);BetweenThunk(&alias,&one,nullptr);Check(hits==2,"same COM queue alias rejected");
 arm(&one);BetweenThunk(nullptr,&one,nullptr);Check(hits==2,"null queue ran callback");
 arm(&one);ClearPendingEnqueueIf(&one,nullptr);BetweenThunk(&q,&one,nullptr);Check(hits==2,"reset list retained callback");
 arm(&two);ClearPendingEnqueueIf(&one,nullptr);BetweenThunk(&q,&two,nullptr);Check(hits==3,"foreign reset destroyed newer work");
 SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){
   ++hits;BetweenThunk(&q,&one,nullptr);
 });BetweenThunk(&q,&one,nullptr);Check(hits==4,"recursive submit invoked twice");
 arm(&one);arm(&two);BetweenThunk(&q,&two,nullptr);Check(hits==5,"second pending work missing");
 BetweenThunk(&q,&one,nullptr);Check(hits==6,"independent pending work was overwritten");
 int selected=0;
 Check(SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){selected=1;}),"initial exact callback refused");
 Check(!SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){selected=2;}),"duplicate exact recording replaced live callback");
 BetweenThunk(&q,&one,nullptr);Check(selected==1,"duplicate insertion changed original owner");
 Check(!SetPendingWork(nullptr,&q,[](ID3D12CommandQueue*){}),"null list accepted");
 Check(!SetPendingWork(&one,nullptr,[](ID3D12CommandQueue*){}),"missing construction queue accepted");
 Check(!SetPendingWork(&one,&q,{}),"empty work accepted");
 std::array<ID3D12CommandList,33> bounded{};int completed=0;
 for(unsigned i=0;i<32;++i)
   Check(SetPendingWork(&bounded[i],&q,[&](ID3D12CommandQueue*){++completed;}),"bounded slot refused too early");
 Check(!SetPendingWork(&bounded[32],&q,[&](ID3D12CommandQueue*){++completed;}),"bounded queue overflow accepted");
 for(unsigned i=32;i>0;--i)BetweenThunk(&q,&bounded[i-1],nullptr);
 Check(completed==32,"bounded work was overwritten or lost");
 Check(SetPendingWork(&bounded[32],&q,[&](ID3D12CommandQueue*){++completed;}),"retired bounded slot was not reusable");
 BetweenThunk(&q,&bounded[32],nullptr);Check(completed==33,"reused bounded slot did not execute");
 arm(&one);arm(&two);ID3D12CommandList* cleared[]{&one,&two};
 ClearPendingEnqueueIfSubmitted(2,cleared);
 Check(!HasPendingWork(&one)&&!HasPendingWork(&two),"submitted-list cleanup retained public work without HIP state");
 BetweenThunk(&q,&one,nullptr);BetweenThunk(&q,&two,nullptr);Check(hits==6,"cleared recording executed again");
 FixtureEvidence::Install();
 auto direct=+[](void* session,void* job,void* queue)->int32_t{
    Check(session==(void*)11 && job==(void*)22 && queue!=nullptr,"lost runtime args");
    FixtureEvidence::FE::Snapshot s{};Check(FixtureEvidence::FE::ReadSnapshot(s),"snapshot failed");
    bool live=false;for(auto& x:s.live)if(x.committed && x.record.outcome==LmvEvidence::Outcome::Running &&
        x.record.correlation.frame==45 && x.record.details.object==22)live=true;
    Check(live,"actual direct runtime call missing owned live span");return -18;
 };
 LmvEvidence::Correlation owned{};owned.valid=owned.Frame;owned.frame=45;
 SetPendingEnqueue((void*)11,(void*)22,direct,nullptr,&one,&q,{},owned);
 owned.frame=46;LmvEvidence::Context newer(owned);BetweenThunk(&q,&one,nullptr);
 Check(Pending().lastEnqueueRc==-18,"incorrect negative runtime return");
 SetPendingEnqueue((void*)11,(void*)22,nullptr,nullptr,&one,&q);BetweenThunk(&q,&one,nullptr);
 LmvEvidence::Snapshot snap{};Check(LmvEvidence::ReadSnapshot(snap),"no direct snapshot");
 unsigned native=0;for(const auto& x:snap.live)if(x.committed && x.record.domain==LmvEvidence::ResultDomain::Lmxxf){
    ++native;Check(x.record.raw==uint32_t(-18) && x.record.correlation.frame==45,"native result/key wrong");
 }Check(native==1,"missing or fabricated runtime calls");
 arm(&one);g_exiting=true;BetweenThunk(&q,&one,nullptr);Check(hits==6,"exit entered private callback");
 Check(Pending().enqueueCalls.load()==1,"public callback invented native HIP calls");
 std::puts("PASS Daniel queue recovery and public between-work exact list/queue/replay/reset/reentrancy/duplicate/capacity controls");
}
'''
source=out/'between.cpp';source.write_text(fixture+body+setter+'}\n'+holder+'\n'+observation+'\n'+tests);binary=out/'between'
command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-pthread',
 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-I'+str(root/'OptiScaler'),'-I'+str(root/'tests'),str(source),'-o',str(binary)]
compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0'
run=subprocess.run([str(binary)],capture_output=True,text=True,env=env,timeout=15) if compiled.returncode==0 else None
report=dict(passed=bool(run and run.returncode==0),compile_exit_code=compiled.returncode,
 exit_code=run.returncode if run else None,stdout=run.stdout if run else '',stderr=run.stderr if run else compiled.stderr,
 production_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
 queue_observation_source_sha256=hashlib.sha256(bridge.read_bytes()).hexdigest(),
 retained_queue_source_sha256=hashlib.sha256(retained.read_bytes()).hexdigest(),command=command,
 boundary='Production between-work and Daniel queue observation with injected COM identities',gpu_executed=False)
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
