#!/usr/bin/env python3
"""Exercise production UI admission, queue deadlines, and predicate retirement."""
import argparse,json,subprocess
from pathlib import Path
from swapchain_lifetime_140 import function

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
fake=(ROOT/'tests/swapchain_queue_idle_140_fake.h').read_text()
fake=fake.replace('inline UINT64 GetTickCount64(){return 0;}','')
fake=fake.replace(', WAIT_FAILED=-1;', ';constexpr DWORD WAIT_FAILED=0xffffffffu;')
fake=fake.replace('inline DWORD GetLastError(){return 8;}', 'inline DWORD nativeLastError=8;inline DWORD GetLastError(){return nativeLastError;}')
fake=fake.replace('inline std::function<void()> onWait;',
'''inline std::function<void()> onWait;
inline uint64_t clockMs=0;inline std::vector<unsigned> requested;
inline std::function<void(unsigned)> onTimedWait;
inline uint64_t GetTickCount64(){return clockMs;}
''')
fake=fake.replace('inline DWORD WaitForSingleObject(HANDLE,unsigned){if(onWait)onWait();return waitResult;}',
'''inline DWORD WaitForSingleObject(HANDLE,unsigned ms){requested.push_back(ms);if(onTimedWait)onTimedWait(ms);else if(onWait)onWait();return waitResult;}''')
(a.out/'fake.h').write_text(fake)
for name in ('GpuFence.h','GpuRetirement.h','QueueIdle.h','StageTiming103.h'):
    (a.out/name).write_bytes((ROOT/'OptiScaler/misc'/name).read_bytes())
for name in ('d3d12.h','windows.h','DeferredRelease.h'):
    (a.out/name).write_text('#pragma once\n#include "fake.h"\n')
ui='''#include "QueueIdle.h"
#include <limits>
#include <cstdio>
#define BUFFER_COUNT 4
#define LOG_ERROR(...)
struct IFGFeature_Dx12{UINT64 _uiAllocatorFenceValues[4]{};ID3D12Fence* _uiFence=nullptr;HANDLE _uiFenceEvent=nullptr;bool WaitForUIAllocator(UINT);};
'''+function('OptiScaler/framegen/IFGFeature_Dx12.cpp','bool IFGFeature_Dx12::WaitForUIAllocator(')+r'''
int main(){
 IFGFeature_Dx12 f; ID3D12Fence fence; f._uiFence=&fence;f._uiFenceEvent=CreateEvent(nullptr,false,false,nullptr);
 assert(f.WaitForUIAllocator(0));assert(!f.WaitForUIAllocator(4));
 f._uiAllocatorFenceValues[0]=5; fence.value=4;
 // The optional UI path must return immediately; a completion event is not needed.
 assert(!f.WaitForUIAllocator(0));assert(requested.empty());
 fence.value=5;assert(f.WaitForUIAllocator(0));assert(requested.empty());
 fence.value=UINT64_MAX;assert(!f.WaitForUIAllocator(0));
 f._uiAllocatorFenceValues[0]=UINT64_MAX;fence.value=100000;assert(!f.WaitForUIAllocator(0));
 f._uiAllocatorFenceValues[0]=5;f._uiFence=nullptr;assert(!f.WaitForUIAllocator(0));
 CloseHandle(f._uiFenceEvent);
 std::puts("PASS optional UI: no waits; exact fence/removed/missing/failed Signal checks");
}
'''
queue=r'''#include "QueueIdle.h"
#include <cstdio>
int main(){
 ID3D12Device device; ID3D12CommandQueue one(&device),two(&device);one.complete=two.complete=false;
 {
  QueueIdle idle(&one);waitResult=WAIT_TIMEOUT;assert(idle.Wait(0)==DXGI_ERROR_WAS_STILL_DRAWING);
  using namespace Lemmylevni::Diagnostics::Stage103;
  auto sample=Read(Kind::FenceWait);assert(sample.phase==Phase::Returned && sample.hasResult && sample.result==WAIT_TIMEOUT && !sample.success);
  requested.clear();const auto start=clockMs;
  onTimedWait=[&](unsigned ms){const auto active=Lemmylevni::Diagnostics::Stage103::Read(Lemmylevni::Diagnostics::Stage103::Kind::FenceWait);
    assert(active.phase==Lemmylevni::Diagnostics::Stage103::Phase::Running && !active.hasResult);
    if(requested.size()==1){clockMs+=ms-10;device.last->value=1;waitResult=WAIT_OBJECT_0;}else{clockMs+=ms;waitResult=WAIT_TIMEOUT;}};
  assert(idle.Wait(75)==DXGI_ERROR_WAS_STILL_DRAWING);
  assert(clockMs-start==75);assert((requested==std::vector<unsigned>{75,10}));
  device.last->value=2;onTimedWait={};DeferredRelease::Collect();
 }
 {
  requested.clear();QueueIdleSet set;set.Add(&one);set.Add(&two);const auto start=clockMs;
  onTimedWait=[&](unsigned ms){clockMs+=ms;waitResult=WAIT_TIMEOUT;};
  assert(set.Wait(75)==DXGI_ERROR_WAS_STILL_DRAWING);
  assert(clockMs-start==75);assert((requested==std::vector<unsigned>{75,0}));
  onTimedWait={};
 }
 {
  using namespace Lemmylevni::Diagnostics::Stage103;
  QueueIdle failed(&one);waitResult=WAIT_FAILED;nativeLastError=8;
  SetObserver(+[](const Sample& sample){if(sample.phase==Phase::Returned)nativeLastError=99;});
  assert(failed.Wait(0)==HRESULT_FROM_WIN32(8));
  const auto sample=Read(Kind::FenceWait);assert(sample.hasResult && !sample.success && sample.result==WAIT_FAILED);
  SetObserver(nullptr);device.last->value=1;
 }
 std::puts("PASS one deadline across prior marker, fresh marker, and independent queues");
}
'''
deferred=(ROOT/'OptiScaler/misc/DeferredRelease.cpp').read_text()
deferred='\n'.join(line for line in deferred.splitlines() if not line.startswith('#include "pch.h"') and not line.startswith('#include "DeferredRelease.h"') and not line.startswith('#include <State.h>'))
collector=r'''#include <algorithm>
#include <chrono>
#include <cassert>
#include <cstdint>
#include <functional>
#include <cstdio>
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
struct State{bool isShuttingDown=false;static State& Instance(){static State s;return s;}};
namespace DeferredRelease{void Enqueue(std::function<void()>,uint64_t=0);void EnqueueWhen(std::function<bool()>,std::function<void()>,uint64_t=0);void DropOwnersExcept(uint64_t);void Process();void Collect();}
'''+deferred+r'''
int main(){
 int freed=0;bool complete=false;
 DeferredRelease::EnqueueWhen([&]{return complete;},[&]{++freed;});
 // Elapsed wall time never overrides an explicit pending GPU predicate.
 entries[0].time-=std::chrono::seconds(10);DeferredRelease::Collect();assert(freed==0);
 complete=true;entries[0].time=std::chrono::steady_clock::now();DeferredRelease::Collect();assert(freed==1&&entries.empty());
 DeferredRelease::Enqueue([&]{++freed;});DeferredRelease::Collect();assert(freed==1);
 entries[0].time-=std::chrono::seconds(3);DeferredRelease::Collect();assert(freed==2&&entries.empty());
 State::Instance().isShuttingDown=true;DeferredRelease::EnqueueWhen([]{return true;},[&]{++freed;});assert(entries.empty());
 std::puts("PASS actual completion predicates bypass age; legacy age-only behavior preserved");
}
'''
records=[]
for name,code in [('ui',ui),('queue',queue),('collector',collector)]:
    cpp=a.out/(name+'.cpp');exe=a.out/name;cpp.write_text(code)
    compile=subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-missing-field-initializers','-I'+str(a.out),str(cpp),'-o',str(exe)],capture_output=True,text=True)
    (a.out/(name+'-compile.log')).write_text(compile.stdout+compile.stderr)
    r=compile if compile.returncode else subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
    (a.out/(name+'.log')).write_text(r.stdout+r.stderr)
    print(name,r.returncode,r.stdout+r.stderr,flush=True)
    records.append(dict(name=name,compiled=compile.returncode==0,passed=r.returncode==0))
(a.out/'results.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in records),cases=records,physical_gpu=False),indent=2)+'\n')
raise SystemExit(0 if all(x['passed'] for x in records) else 1)
