#!/usr/bin/env python3
"""Actual native observation guards; CPU D3D/Detours boundaries, no GPU claim."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];a.out.mkdir(parents=True,exist_ok=True)
source=root/'OptiScaler/framegen/lifecycle/NativeRecordingProof103.h'
body=source.read_text().split('namespace FrameLifecycle::Dx12',1)[1]
hooks=root/'OptiScaler/hooks/D3D12_Hooks.cpp';hook_source=hooks.read_text()
start=hook_source.index('static bool ObserveRecordingUse103(');end=hook_source.index('{',start)+1;depth=1
while depth:depth+=(hook_source[end]=='{')-(hook_source[end]=='}');end+=1
hybrid=hook_source[start:end]
prefix=r'''
#include <array>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <map>
using UINT=unsigned;using HRESULT=int;
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define IID_PPV_ARGS(p) nullptr,reinterpret_cast<void**>(p)
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0;
struct GUID{unsigned a;unsigned short b,c;unsigned char d[8];};
struct ID3D12Device {
 std::array<unsigned char,32> bytes{};unsigned stored=0;bool failSet=false,failGet=false;
 HRESULT SetPrivateData(GUID,UINT n,const void* p){if(failSet)return -1;assert(n<=bytes.size());stored=n;memcpy(bytes.data(),p,n);return 0;}
 HRESULT GetPrivateData(GUID,UINT* n,void* p){if(failGet||!*n||!stored)return -1;memcpy(p,bytes.data(),stored);*n=stored;return 0;}
};
struct ID3D12GraphicsCommandList {
 void** vtable;ID3D12Device* device;int type=0;bool failGet=false;
 int GetType(){return type;}
 HRESULT GetDevice(void*,void** p){if(failGet)return -1;*p=device;return 0;}
};
namespace FrameLifecycle::Dx12 {
template<class T>struct ComPtr{T* p=nullptr;T* operator->(){return p;}explicit operator bool()const{return p!=nullptr;}T** operator&(){return &p;}};
struct UseBoundary {
 std::map<std::uintptr_t,unsigned> resets;bool opened=false,lastLogical=false;bool (*observer)(std::uintptr_t)=nullptr;
 unsigned Open(std::uintptr_t,bool logical){lastLogical=logical;opened=true;return 1;}
 void SetObserver(bool(*fn)(std::uintptr_t)){observer=fn;}
 void Reset(std::uintptr_t id){++resets[id];}
};
inline UseBoundary& Uses(){static UseBoundary u;return u;}
}
namespace slxefg {struct RecordingBoundary{bool available=false;bool Snapshot(std::uintptr_t){return available;}};
inline RecordingBoundary& Recordings(){static RecordingBoundary b;return b;}}
namespace FrameLifecycle::Dx12
'''
cases=r'''
int main(){
 using namespace FrameLifecycle::Dx12;
 ID3D12Device a,b;std::array<void*,11> vt{};
 NativeUseTargets103 targets{reinterpret_cast<void*>(10),reinterpret_cast<void*>(2)};
 vt[10]=targets.reset;vt[2]=targets.release;
 ID3D12GraphicsCommandList list{vt.data(),&a},other{vt.data(),&b};
 auto id=reinterpret_cast<std::uintptr_t>(&list);
 assert(!BindNativeRecordingDevice103(&a,true)); // no committed Reset/Release hooks
 nativeUseTargets103=&targets;
 assert(!BindNativeRecordingDevice103(&a,false)); // no Execute observation
 assert(!ObserveNativeRecording103(id)); // no actual device cookie
 a.failSet=true;assert(!BindNativeRecordingDevice103(&a,true));a.failSet=false;
 assert(BindNativeRecordingDevice103(&a,true)&&Uses().observer);
 assert(ObserveNativeRecording103(id)&&Uses().opened);
 assert(!ObserveNativeRecording103(reinterpret_cast<std::uintptr_t>(&other))); // device/address isolation
 list.type=1;assert(!ObserveNativeRecording103(id));list.type=0;
 vt[10]=reinterpret_cast<void*>(11);assert(!ObserveNativeRecording103(id));vt[10]=targets.reset;
 vt[2]=reinterpret_cast<void*>(3);assert(!ObserveNativeRecording103(id));vt[2]=targets.release;
 a.failGet=true;assert(!ObserveNativeRecording103(id));a.failGet=false;
 list.failGet=true;assert(!ObserveNativeRecording103(id));list.failGet=false;
 a.stored=1;assert(!ObserveNativeRecording103(id));assert(BindNativeRecordingDevice103(&a,true));
 {NativeResetObservation103 failed(&list);failed.Complete(-1);}assert(Uses().resets[id]==0);
 {NativeResetObservation103 outer(&list);{NativeResetObservation103 forwarded(&list);forwarded.Complete(0);}outer.Complete(0);}
 assert(Uses().resets[id]==1);
 auto otherId=reinterpret_cast<std::uintptr_t>(&other);
 {NativeResetObservation103 outer(&list);{NativeResetObservation103 nested(&other);nested.Complete(0);}outer.Complete(0);}
 assert(Uses().resets[id]==2&&Uses().resets[otherId]==1);
 assert(NativeResetObservation103::active==nullptr);
 assert(ObserveRecordingUse103(id)&&!Uses().lastLogical);
 list.type=1;slxefg::Recordings().available=true;
 assert(ObserveRecordingUse103(id)&&Uses().lastLogical); // actual proxy metadata restores an evicted empty registration
 slxefg::Recordings().available=false;assert(!ObserveRecordingUse103(id)); // escaped/unknown proxy has no proof
}
'''
cpp=a.out/'native.cpp';exe=a.out/'native';cpp.write_text(prefix+body+hybrid+cases)
cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie',str(cpp),'-o',str(exe)]
results=[]
for name,command in [('compile',cmd),('observation-and-reset',[str(exe)])]:
 r=subprocess.run(command,capture_output=True,text=True,timeout=30);(a.out/(name+'.log')).write_text(r.stdout+r.stderr)
 results.append(dict(name=name,command=command,exit_code=r.returncode));print(name,r.returncode,r.stdout+r.stderr)
 if r.returncode:break
ok=len(results)==2 and all(r['exit_code']==0 for r in results)
(a.out/'results.json').write_text(json.dumps(dict(passed=ok,checks=18,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),hook_source_sha256=hashlib.sha256(hooks.read_bytes()).hexdigest(),
 scope='Actual native lifecycle guard bodies; device/vtable/Detours/registry boundaries; no Windows/GPU execution',results=results),indent=2)+'\n')
raise SystemExit(not ok)
