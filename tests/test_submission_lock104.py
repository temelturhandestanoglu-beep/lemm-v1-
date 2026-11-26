#!/usr/bin/env python3
"""Actual submission/temporal entries: two threads and a distinct raw callback.

The real AE recorder attaches real temporal tags. Native D3D, depth metadata and
the optional logical observer are explicit boundaries; both locks and all entry
functions run unchanged. This is a CPU lock-order regression, not a GPU test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from test_submission_owner104 import function


BOUNDARIES = r'''
#include <thread>
#include <chrono>
#include <atomic>
#define __uuidof(T) reinterpret_cast<void*>(104)
namespace Dx12SceneDepth {
using RawExecute=DlssNr::Submission::PFN_RawExecuteCommandLists;
inline thread_local unsigned forwardingNative=0;
inline thread_local unsigned physicalDepth=0;
inline RawExecute fixtureRaw=nullptr;
inline RawExecute QueueRaw(ID3D12CommandQueue*,bool=true){return fixtureRaw;}
inline Microsoft::WRL::ComPtr<IUnknown> Identity(IUnknown* object){return Microsoft::WRL::ComPtr<IUnknown>(object);}
inline void VirtualExecute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){q->ExecuteCommandLists(n,lists);}
// Depth metadata is not under review in this lock test.
struct SubmissionBook{
 using PhysicalOrder=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*,RawExecute);
 inline static std::atomic<PhysicalOrder> physicalOrder{};
 static SubmissionBook& Instance(){static SubmissionBook book;return book;}
 void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,RawExecute raw){raw(q,n,lists);}
};
// @PHYSICAL_BODIES@
}
namespace DlssNr::Submission::Hooks {
// @EXECUTE_MUTEX@
using BetweenFn=void(*)(ID3D12CommandQueue*,ID3D12CommandList*,void*);
using BetweenCallback=void(*)(ID3D12CommandQueue*,void*);
using PFN_ExecuteCommandLists=DlssNr::Submission::PFN_RawExecuteCommandLists;
struct ILogicalCommandList{
 ID3D12CommandList* UnsplitNativeList(){return nullptr;}
 HRESULT ExecuteOnWithBetween(ID3D12CommandQueue*,BetweenCallback,void*){return E_FAIL;}
 void Release(){}
};
// No logical facade is submitted by this fixture; the native GPU use registry
// still executes inside the real PhysicalExecute body.
struct LogicalUseSubmission103{
 LogicalUseSubmission103(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){}
 void Complete(){}
};
struct BatchNotifications{
 void(*before)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*)=nullptr;
 void(*after)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*)=nullptr;
};
// @EXPANDED_BODY@
}
namespace DlssNr::Submission {using ILogicalCommandList=Hooks::ILogicalCommandList;}
template<class T>void* FixtureIid104(T**){return nullptr;}
template<>void* FixtureIid104(DlssNr::Submission::ILogicalCommandList**){return reinterpret_cast<void*>(104);}
#undef IID_PPV_ARGS
#define IID_PPV_ARGS(p) FixtureIid104(p),reinterpret_cast<void**>(p)
// @DANIEL_BODIES@
struct NativeLockList104:ID3D12GraphicsCommandList{
 HRESULT QueryInterface(void* iid,void** result) override{
  if(iid==reinterpret_cast<void*>(104)){*result=nullptr;return E_NOINTERFACE;}
  return IUnknown::QueryInterface(iid,result);
 }
};
'''

MAIN = r'''
static std::atomic<bool> outerInRaw104=false,contenderStarted104=false,contenderHasExecute104=false,finished104=false;
static std::atomic<unsigned> rawCalls104=0;
static ID3D12CommandList* outerList104=nullptr;
static ID3D12CommandList* nestedList104=nullptr;
static bool danielCase104=false;
static bool WaitFlag104(const std::atomic<bool>& flag,unsigned milliseconds){
 const auto until=std::chrono::steady_clock::now()+std::chrono::milliseconds(milliseconds);
 while(!flag.load(std::memory_order_acquire)&&std::chrono::steady_clock::now()<until)std::this_thread::yield();
 return flag.load(std::memory_order_acquire);
}
static void NativeRaw104(ID3D12CommandQueue*,UINT n,ID3D12CommandList*const*){
 assert(n==1);++rawCalls104;
}
static void ReentrantRaw104(ID3D12CommandQueue* queue,UINT n,ID3D12CommandList*const* lists){
 assert(n==1&&lists[0]==outerList104);
 if(!danielCase104){
 outerInRaw104.store(true,std::memory_order_release);
 assert(WaitFlag104(contenderStarted104,1500));
 // Separate locks let T2 own Execute while T1 still owns Temporal. With one
 // shared recursive gate, T2 cannot enter yet, and this bounded wait expires.
 (void)WaitFlag104(contenderHasExecute104,150);
 }
 DlssNr::Submission::Hooks::ExecuteExpanded(queue,1,&nestedList104,nullptr,nullptr,NativeRaw104);
 NativeRaw104(queue,n,lists);
}
static void OwnedHookRaw104(ID3D12CommandQueue* queue,UINT n,ID3D12CommandList*const* lists){
 Dx12SceneDepth::PhysicalExecute(queue,n,lists,ReentrantRaw104);
}
int main(int argc,char** argv){
 assert(argc==2);const std::string mode=argv[1];(void)&CleanupRenderTargetDx12;
 danielCase104=mode!="direct-reentrant";
 AeFixture104 h;auto& uses=FrameLifecycle::Dx12::Uses();
 NativeLockList104 outer,inner,concurrent;
 std::array<NativeLockList104*,3> lists{&outer,&inner,&concurrent};
 std::array<FrameLifecycle::Dx12::RecordingUse103,3> tokens;
 for(unsigned i=0;i<lists.size();++i){
  lists[i]->device=&h.device;const auto id=reinterpret_cast<std::uintptr_t>(lists[i]);
  const auto generation=uses.Open(id);assert(generation);
  assert(h.ae->Dispatch(lists[i],&h.colors[i],64,32,1,1,false));
  tokens[i]=uses.CaptureRecording(id,generation);assert(tokens[i]);
  assert(FrameLifecycle::Dx12::TemporalTag104(lists[i]));
 }
 // Prepare the native-boundary queues before racing; driver fence allocation
 // is not part of this lock oracle.
 assert(FrameLifecycle::Dx12::Timelines().Signal(&h.queue));
 assert(FrameLifecycle::Dx12::Timelines().Signal(&h.other));
 outerList104=&outer;nestedList104=&inner;Dx12SceneDepth::fixtureRaw=ReentrantRaw104;
 if(danielCase104){
  DanielRuntime::Gpu::Get().armed=true;
  Dx12SceneDepth::SubmissionBook::physicalOrder=DanielRuntime::Gpu::OrderedPhysical;
  DanielRuntime::Gpu::beforeRead104=[](ID3D12CommandList* list){
   if(list!=outerList104||outerInRaw104.exchange(true))return;
   assert(WaitFlag104(contenderStarted104,1500));
   (void)WaitFlag104(contenderHasExecute104,150);
  };
 }
 if(mode=="daniel-owned")Dx12SceneDepth::fixtureRaw=OwnedHookRaw104;
 std::thread watchdog([]{
  if(!WaitFlag104(finished104,2000)){
   std::fprintf(stderr,"FAIL: actual entries deadlocked; outer raw=%d contender owns Execute=%d\n",
    int(outerInRaw104.load()),int(contenderHasExecute104.load()));
   std::fflush(stderr);std::_Exit(104);
  }
 });
 std::thread contender([&]{
  assert(WaitFlag104(outerInRaw104,1500));contenderStarted104.store(true,std::memory_order_release);
  const DlssNr::Submission::Hooks::BatchNotifications observer{
   [](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){contenderHasExecute104.store(true,std::memory_order_release);},nullptr};
  ID3D12CommandList* list=&concurrent;
  DlssNr::Submission::Hooks::ExecuteExpanded(&h.other,1,&list,nullptr,nullptr,NativeRaw104,&observer);
 });
 if(mode=="daniel-owned")assert(DanielRuntime::Gpu::ExecuteOwned(&h.queue,1,&outerList104));
 else Dx12SceneDepth::LogicalPhysicalExecute(&h.queue,1,&outerList104);
 contender.join();finished104.store(true,std::memory_order_release);watchdog.join();
 assert(rawCalls104==3&&contenderHasExecute104);
 for(unsigned i=0;i<lists.size();++i){
  assert(tokens[i]->executions==1&&!tokens[i]->unknown&&tokens[i]->pending==0);
  uses.Released(reinterpret_cast<std::uintptr_t>(lists[i]));
  lists[i]->SetPrivateDataInterface(FrameLifecycle::Dx12::TemporalRecordingGuid104,nullptr);
 }
 h.Complete();std::puts("PASS: actual direct/expanded/temporal entries complete across two threads and nested raw callback; each batch submitted once");
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--cases',nargs='+',default=['direct-reentrant','daniel-direct','daniel-owned'])
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    root=Path(__file__).resolve().parents[1]
    hooks=root/'OptiScaler/dlssnr/submission/SubmissionHooks.h'
    depth=root/'OptiScaler/dlssnr/amd/DepthSubmission.h'
    temporal=root/'OptiScaler/framegen/lifecycle/TemporalSubmission104.h'
    tls=root/'OptiScaler/dlssnr/submission/SubmissionTls.h'
    daniel=root/'OptiScaler/framegen/nvngx/DanielRuntimeGpu.cpp'
    hs,ds=hooks.read_text(),depth.read_text()
    mutex=next(line for line in hs.splitlines() if line.startswith('inline ') and ' g_executeMu' in line)
    bodies='\n'.join(function(ds,sig)+(';' if sig.startswith('class ') else '') for sig in
        ['class TemporalPhysicalScope104','inline void PhysicalExecute(','inline void LogicalPhysicalExecute('])
    dg=daniel.read_text()
    daniel_bodies='''\nnamespace DanielRuntime::Gpu {\nusing Submit=void(*)(void*);\nusing Microsoft::WRL::ComPtr;\nconstexpr UINT FgRole=1,NrRole=2;\nstruct IRecording;\n'''
    daniel_bodies+=next(line for line in dg.splitlines() if line.startswith('constexpr GUID TimelineTag'))+'\n'
    for sig in ['struct Timeline\n','struct StartupOutput','struct State\n','struct IRecording : IUnknown']:
        daniel_bodies+=function(dg,sig)+';\n'
    daniel_bodies+=function(dg,'State& Get()')+'\n'
    daniel_bodies+='''inline void(*beforeRead104)(ID3D12CommandList*)=nullptr;
constexpr HRESULT DXGI_ERROR_NOT_FOUND=-104;
HRESULT Read(ID3D12CommandList* list,ComPtr<IRecording>&){if(beforeRead104)beforeRead104(list);return DXGI_ERROR_NOT_FOUND;}
'''
    for sig in ['bool Completed(','bool FgCompleted(','bool Initialize(','Timeline* FgTimeline(',
                'bool OrderBatch(ID3D12CommandQueue* q,','void OrderedPhysical(','bool ExecuteOwned(']:
        daniel_bodies+=function(dg,sig)+'\n'
    daniel_bodies+='}\n'
    fixture=(root/'tests/ae_temporal104.cpp.in').read_text().split('int main(int argc,char** argv)',1)[0]
    # Numeric shader assertions belong to the AE suite, not this lock oracle.
    fixture=fixture[:fixture.index('static float ReadExposure104(')]
    fixture+=BOUNDARIES.replace('// @PHYSICAL_BODIES@',bodies).replace('// @EXECUTE_MUTEX@',mutex).replace('// @DANIEL_BODIES@',daniel_bodies).replace(
        '// @EXPANDED_BODY@',function(hs,'inline void ExecuteExpanded('))+MAIN
    path=a.out/'lock.cpp.in';path.write_text(fixture)
    cmd=[sys.executable,str(root/'tests/test_shader_helper_lifetime103.py'),'--out',str(a.out/'native'),
         '--fixture',str(path.resolve()),'--cases',*a.cases]
    run=subprocess.run(cmd,cwd=root,capture_output=True,text=True)
    (a.out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr,end='')
    (a.out/'lock-results.json').write_text(json.dumps(dict(passed=run.returncode==0,exit_code=run.returncode,
        command=cmd,source_sha256={str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest()
        for x in [hooks,depth,temporal,tls,daniel]},
        scope='Actual ExecuteExpanded, LogicalPhysicalExecute, PhysicalExecute, TemporalPhysicalScope104, ExecuteTemporal104, Daniel OrderBatch/ExecuteOwned and AE tags; native D3D/driver, Daniel tag reads, depth metadata and optional logical-observer boundaries; CPU only'),indent=2)+'\n')
    return run.returncode


if __name__=='__main__':raise SystemExit(main())
