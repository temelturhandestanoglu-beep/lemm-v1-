"""Compile literal production Tracker::NewLane/Handoff/Retire methods with deterministic mock D3D12 queues.
Targeted source contract test only, NOT native Windows or physical GPU acceptance."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import json

ROOT = Path(__file__).resolve().parent
HEADER = ROOT/'Dx12SceneDepth.h'
SOURCE = HEADER.read_text()
sha=hashlib.sha256(HEADER.read_bytes()).hexdigest()


def method(name):
    m = re.search(r'    (?:std::shared_ptr<RetirementLane>|void) '+name+r'\([^\n]+\)\n    \{',SOURCE)
    if not m: raise ValueError('missing '+name)
    i=SOURCE.index('{',m.start())
    depth=0
    for j in range(i,len(SOURCE)):
        if SOURCE[j]=='{': depth+=1
        elif SOURCE[j]=='}':
            depth-=1
            if depth==0:return SOURCE[m.start():j+1]
    raise ValueError('unbalanced '+name)

methods='\n\n'.join(method(x) for x in ('NewLane','Handoff','Retire'))
pre=r'''
#include <cassert>
#include <cstdint>
#include <iostream>
#include <memory>
#include <vector>
#include <stdexcept>
#include <string>
using UINT64=uint64_t;
using HRESULT=int;
constexpr int D3D12_FENCE_FLAG_NONE=0;
#define FAILED(hr) ((hr)<0)
#define IID_PPV_ARGS(addr) (addr)
struct RefBase { int refs=1; virtual ~RefBase(){} void AddRef(){++refs;} void Release(){if(--refs==0) delete this;} };
struct ID3D12Fence:RefBase {UINT64 completed=0;};
struct ID3D12Device:RefBase {int ident=0;int CreateFence(UINT64 init,int,ID3D12Fence** o){*o=new ID3D12Fence;(*o)->completed=init;return 0;}};
template<class T> class ComPtr {
 T* p=nullptr;
 public:
 ComPtr()=default;ComPtr(T* v):p(v){if(p)p->AddRef();}
 ComPtr(const ComPtr& x):p(x.p){if(p)p->AddRef();}
 ComPtr(ComPtr&& x) noexcept:p(x.p){x.p=nullptr;}
 ~ComPtr(){if(p)p->Release();}
 ComPtr& operator=(T* v){if(v)v->AddRef();if(p)p->Release();p=v;return *this;}
 ComPtr& operator=(ComPtr x){std::swap(p,x.p);return *this;}
 T* Get() const{return p;}
 T* operator->() const{return p;}
 explicit operator bool() const{return p!=nullptr;}
 bool operator!() const{return p==nullptr;}
 T** operator&(){assert(!p);return &p;}
};
struct ID3D12CommandQueue:RefBase {
 ID3D12Device* d;
 bool failSignal=false,failWait=false;
 int signalCount=0,waitCount=0;
 struct Op{int type; ID3D12Fence* fence;UINT64 value;};
 std::vector<Op> ops;
 explicit ID3D12CommandQueue(ID3D12Device* x):d(x){d->AddRef();}
 ~ID3D12CommandQueue(){d->Release();}
 int GetDevice(ID3D12Device** o){*o=d;d->AddRef();return 0;}
 int Signal(ID3D12Fence* f,UINT64 v){++signalCount;if(failSignal)return -1;ops.push_back({1,f,v});return 0;}
 int Wait(ID3D12Fence* f,UINT64 v){++waitCount;if(failWait)return -1;ops.push_back({2,f,v});return 0;}
 // Run queued GPU signals only until an unresolved queue wait; models independent queues.
 void Drain(){size_t consume=0;for(const auto& op:ops){if(op.type==2 && op.fence->completed<op.value)break;
       if(op.type==1)op.fence->completed=op.value;++consume;}ops.erase(ops.begin(),ops.begin()+consume);}
};
struct IUnknown:RefBase {int* destroyed;explicit IUnknown(int* d):destroyed(d){}~IUnknown(){++*destroyed;}};
namespace GpuRetirement {
struct Batch {
 ID3D12Fence* fence;UINT64 target;std::vector<IUnknown*> objects;std::vector<RefBase*> held;
 static inline std::vector<Batch*> pending;
 Batch(ID3D12Fence* f,UINT64 v):fence(f),target(v){f->AddRef();}
 ~Batch(){for(auto o:objects)o->Release();for(auto* h:held)h->Release();fence->Release();}
 template<class T>void Keep(T* obj){obj->AddRef();held.push_back(obj);}
 void Take(IUnknown*& o){assert(o);objects.push_back(o);o=nullptr;}
 void Schedule(){pending.push_back(this);}
 static void Drain(){for(auto it=pending.begin();it!=pending.end();){auto* p=*it;
    if(p->fence->completed>=p->target){delete p;it=pending.erase(it);} else ++it;}}
};
}
class Tracker {
 static void Check(HRESULT hr,const char* msg){if(FAILED(hr))throw std::runtime_error(msg);}
 public:
 struct RetirementLane {ComPtr<ID3D12CommandQueue> queue; ComPtr<ID3D12Fence> fence;UINT64 nextValue=0;};
 struct RetiredObject {uint64_t frame;std::shared_ptr<RetirementLane> lane;IUnknown* object;};
 ComPtr<ID3D12CommandQueue> queue;
 ComPtr<ID3D12Device> device;
 ComPtr<ID3D12Fence> fence;
 UINT64 fenceValue=0;
 uint64_t frames=0;
 std::shared_ptr<RetirementLane> activeLane;
 std::vector<RetiredObject> graveyard;
'''
post=r'''
};
int main(){
  auto* device=new ID3D12Device;
  auto* a=new ID3D12CommandQueue(device);
  auto* b=new ID3D12CommandQueue(device);
  Tracker t;t.device=device;t.queue=a;t.activeLane=t.NewLane(a);
  assert(device->CreateFence(0,0,&t.fence)==0);
  int freedA=0,freedB=0;
  std::vector<IUnknown*> old{new IUnknown(&freedA)};
  t.Retire(old,t.activeLane);
  assert(old.empty());
  // Old compute work remains on A; handoff is queued A Signal -> B Wait.
  t.Handoff(b);
  assert(a->signalCount==1&&b->waitCount==1&&b->ops[0].type==2);
  const auto aLane=t.activeLane;
  t.activeLane=t.NewLane(b);t.queue=b;
  t.frames=3;
  std::vector<IUnknown*> recent{new IUnknown(&freedB)};
  t.Retire(recent,t.activeLane);
  // A retirement fence must be signalled on original A, not B.
  assert(a->signalCount==2);
  assert(b->signalCount==0);
  // B's queued wait is blocked until A completes, and cannot advance either A fence.
  b->Drain();GpuRetirement::Batch::Drain();
  assert(freedA==0&&freedB==0);
  // Final A work proves A's object safe, regardless of B's later progress.
  a->Drain();GpuRetirement::Batch::Drain();
  assert(freedA==1);
  b->Drain();GpuRetirement::Batch::Drain();
  assert(freedB==0); // B's object only 0 frames old
  t.frames=6;
  std::vector<IUnknown*> empty;
  t.Retire(empty,t.activeLane);
  b->Drain();GpuRetirement::Batch::Drain();
  assert(freedB==1);
  // Failed signal retains pending raw object, no release, and a later retry succeeds.
  int failureFreed=0;
  t.frames=7;
  std::vector<IUnknown*> failure{new IUnknown(&failureFreed)};
  t.Retire(failure,t.activeLane);
  t.frames=10;b->failSignal=true;
  t.Retire(empty,t.activeLane);
  assert(t.graveyard.size()==1&&failureFreed==0);
  b->failSignal=false;t.Retire(empty,t.activeLane);
  b->Drain();GpuRetirement::Batch::Drain();
  assert(failureFreed==1&&t.graveyard.empty());
  // Unrelated device switch cannot re-use the live conversion fence.
  auto* otherD=new ID3D12Device;
  auto* c=new ID3D12CommandQueue(otherD);
  bool rejected=false;try{t.Handoff(c);}catch(const std::runtime_error&){rejected=true;}
  assert(rejected);
  // Same-owner no extra signals or waits.
  int oldSignals=b->signalCount,oldWaits=b->waitCount;
  t.Handoff(b);assert(b->signalCount==oldSignals&&b->waitCount==oldWaits);
  c->Release();otherD->Release();a->Release();b->Release();device->Release();
  std::cout<<"{\"isolated_mock_test\":\"pass\",\"old_queue_release_safe\":true,\"cross_queue_handoff\":true,\"signal_failure_retained\":true,\"different_device_rejected\":true}"<<std::endl;
}
'''
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/'test.cpp'; exe=Path(d)/'test'
    src.write_text(pre+methods+'\n'+post)
    p=subprocess.run(['clang++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-omit-frame-pointer',str(src),'-o',str(exe)],capture_output=True,text=True)
    if p.returncode: print(p.stdout+p.stderr);raise SystemExit(p.returncode)
    p2=subprocess.run([str(exe)],capture_output=True,text=True)
    if p2.returncode: print(p2.stdout+p2.stderr);raise SystemExit(p2.returncode)
    result=json.loads(p2.stdout)
    print(json.dumps({'source_sha256':sha,'clang_compile_exit':p.returncode,'mock_runtime_exit':p2.returncode,'tests':result},sort_keys=True))
