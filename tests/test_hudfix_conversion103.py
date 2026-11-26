#!/usr/bin/env python3
"""Real HUD conversion branch and state envelope; native/FG calls are boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--source-ref');a=p.parse_args()
a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
path='OptiScaler/hudfix/Hudfix_Dx12.cpp'
source=subprocess.check_output(['git','show',a.source_ref+':'+path],cwd=ROOT,text=True) if a.source_ref else (ROOT/path).read_text()

def block(text,start):
    lo=text.index(start);begin=text.index('{',lo);depth=1;end=begin+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[lo:end]

branch=block(source[source.index('bool Hudfix_Dx12::CheckForHudless('):], '            if (_formatTransfer[fIndex] != nullptr)')
direct=block(source[source.index('            LOG_DEBUG("Using _captureBuffer");'):], '            if (fg != nullptr)')
scope=block(source,'class ScopedHudlessConversion103')+';' if 'class ScopedHudlessConversion103' in source else ''
unit=r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <memory>
#include <optional>
#include <string>
#include "dlssnr/amd/GraphicsTracker.h"
#include "dlssnr/amd/GraphicsRestore.h"
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define IID_PPV_ARGS(p) nullptr,reinterpret_cast<void**>(p)
#define FAILED(x) ((x)<0)
using HRESULT=int;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_RESOURCE_STATE_COPY_DEST=1;
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=3;
struct ID3D12Device{int refs=1;void AddRef(){++refs;}void Release(){--refs;}int GetDeviceRemovedReason(){return 0;}};
struct ID3D12Resource {int state=D3D12_RESOURCE_STATE_COPY_DEST;};
struct ID3D12GraphicsCommandList {
 ID3D12Device* device=nullptr;int kind=D3D12_COMMAND_LIST_TYPE_DIRECT,dispatches=0,restores=0;
 std::uint64_t pipeline=7;int GetType(){return kind;}
 HRESULT GetDevice(void*,void** out){*out=device;if(device)device->AddRef();return device?0:-1;}
};
namespace Microsoft::WRL {
template<class T>class ComPtr{T* ptr=nullptr;public:~ComPtr(){if(ptr)ptr->Release();}
 T* Get()const{return ptr;}T* operator->()const{return ptr;}explicit operator bool()const{return ptr!=nullptr;}
 T** operator&(){return &ptr;}};
}
namespace D3D12Hooks {bool tracking=true;bool IsRootSignatureTrackingEnabled(){return tracking;}
 void SetRootSignatureTracking(bool enabled){tracking=enabled;}}
bool skipHeap=false;
struct ScopedSkipHeapCapture{bool old=skipHeap;ScopedSkipHeapCapture(){skipHeap=true;}~ScopedSkipHeapCapture(){skipHeap=old;}};
bool pinAllowed=true;
namespace AmdPreSr::GraphicsSnap {
bool PinOmForRestore(ID3D12Device*,const GraphicsSnapshot&){return pinAllowed;}
void ApplyRestorePlan(ID3D12GraphicsCommandList* list,const GraphicsSnapshot& snapshot,const RestorePlan&){
 ++list->restores;list->pipeline=snapshot.pso;
}
}
namespace FrameLifecycle::Dx12 {
using RecordingUse103=std::shared_ptr<std::pair<std::uintptr_t,std::uint64_t>>;
struct UseBoundary {bool admit=true,capture=true;std::uint64_t Generation(std::uintptr_t){return 1;}
 RecordingUse103 CaptureRecording(std::uintptr_t list,std::uint64_t generation){
  return capture?std::make_shared<std::pair<std::uintptr_t,std::uint64_t>>(list,generation):nullptr;}
 bool KeepBatch(std::uintptr_t,std::uint64_t,std::initializer_list<ID3D12Resource*>,
                std::initializer_list<ID3D12Resource*>,std::initializer_list<ID3D12Resource*>){return admit;}};
UseBoundary& Uses(){static UseBoundary b;return b;}
}
bool CaptureObjectMatchesDevice(ID3D12Device* device,ID3D12GraphicsCommandList* list){return list && list->device==device;}
enum class FG_ResourceType{HudlessColor};enum class FG_ResourceValidity{UntilPresent};
struct Dx12Resource{FG_ResourceType type;FG_ResourceValidity validity;ID3D12GraphicsCommandList* cmdList=nullptr;
 FrameLifecycle::Dx12::RecordingUse103 copyProducer103;
 ID3D12Resource* resource=nullptr;int left=0,top=0,width=0,height=0,state=0,frameIndex=0;};
struct Fg {ID3D12GraphicsCommandList* ui=nullptr;bool accept=true;int sets=0;Dx12Resource last;
 ID3D12GraphicsCommandList* GetUICommandList(){return ui;}
 int GetIndexWillBeDispatched(){return 0;}
 bool SetResource(Dx12Resource* value){++sets;last=*value;return accept;}};
struct Transfer {ID3D12Resource output,alternate;ID3D12Resource* selected=&output;bool ok=true,rotate=false;
 ID3D12Resource* Buffer(){return selected;}
 bool CreateBufferResource(ID3D12Device*,ID3D12Resource*,int){if(rotate)selected=&alternate;return true;}
 bool Dispatch(ID3D12GraphicsCommandList* list,ID3D12Resource*,ID3D12Resource*){
  if(!ok)return false;
  ++list->dispatches;list->pipeline=99;return true;
 }};
struct S {Fg* currentFG=nullptr;ID3D12Device* currentD3D12Device=nullptr;
 struct {struct{int Width=64,Height=32;}BufferDesc;}currentSwapchainDesc;} s;
void ResourceBarrier(ID3D12GraphicsCommandList*,ID3D12Resource* r,int from,int to){assert(r->state==from);r->state=to;}
@SCOPE@
struct Harness {
 Transfer transfer;Transfer* _formatTransfer[1]={&transfer};ID3D12Resource captured;
 ID3D12Resource* _captureBuffer[1]={&captured};std::atomic<bool> _skipHudlessChecks{false};
 bool Run(ID3D12GraphicsCommandList* cmdList,Fg* fg){int fIndex=0;do{@BRANCH@ return true;}while(false);return false;}
 bool RunDirect(ID3D12GraphicsCommandList* cmdList,Fg* fg){int fIndex=0;do{@DIRECT@ return true;}while(false);return false;}
};
void Observe(ID3D12GraphicsCommandList& list){using namespace AmdPreSr::GraphicsSnap;
 auto& tracker=GraphicsTracker();tracker.SetEnabled(true);const auto id=reinterpret_cast<std::uint64_t>(&list);
 tracker.OnCreate(id,list.pipeline);
}
int main(int argc,char**argv){assert(argc==2);const std::string mode=argv[1];
 ID3D12Device device;ID3D12GraphicsCommandList game,ui;game.device=ui.device=&device;
 Fg fg;fg.ui=&ui;s.currentFG=&fg;s.currentD3D12Device=&device;Harness h;
 if(mode!="unknown")Observe(game);
 if(mode=="pin_failure")pinAllowed=false;
 if(mode=="compute_list")game.kind=1;
 if(mode=="predication")AmdPreSr::GraphicsSnap::GraphicsTracker().ReportPredication(reinterpret_cast<std::uint64_t>(&game),1,0,0);
 if(mode=="dispatch_failure")h.transfer.ok=false;
 if(mode=="tag_failure")fg.accept=false;
 if(mode=="admission_failure")FrameLifecycle::Dx12::Uses().admit=false;
 if(mode=="producer_unknown" || mode=="direct_unknown")FrameLifecycle::Dx12::Uses().capture=false;
 if(mode=="rotated_output")h.transfer.rotate=true;
 const bool result=mode.starts_with("direct_")?h.RunDirect(&game,&fg):h.Run(&game,&fg);
 if(mode=="direct_success"){
  assert(result && game.dispatches==0 && fg.sets==1 && fg.last.resource==&h.captured);
  assert(fg.last.copyProducer103 && fg.last.copyProducer103->first==reinterpret_cast<std::uintptr_t>(&game) &&
         fg.last.copyProducer103->second==1);
 }else if(mode=="success" || mode=="rotated_output"){
  assert(result && game.dispatches==1 && ui.dispatches==0 && fg.sets==1 && fg.last.cmdList==&game);
  assert(game.restores==1 && game.pipeline==7);
  assert(fg.last.copyProducer103 && fg.last.copyProducer103->first==reinterpret_cast<std::uintptr_t>(&game) &&
         fg.last.copyProducer103->second==1);
 }else if(mode=="tag_failure"){
  assert(!result && game.dispatches==1 && ui.dispatches==0 && game.restores==1 && game.pipeline==7);
 }else{
  assert(!result && game.dispatches==0 && ui.dispatches==0 && fg.sets==0 && game.restores==0);
 }
 assert(h.captured.state==D3D12_RESOURCE_STATE_COPY_DEST && D3D12Hooks::tracking && !skipHeap);
 assert(!AmdPreSr::GraphicsSnap::RestoreArmed() && device.refs==1);
 std::printf("PASS %s\n",mode.c_str());
}
'''.replace('@SCOPE@',scope).replace('@BRANCH@',branch).replace('@DIRECT@',direct)
cpp=a.out/'actual-hudfix-conversion.cpp';binary=a.out/'actual-hudfix-conversion';cpp.write_text(unit)
cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-fsanitize=address,undefined',
     '-fno-omit-frame-pointer','-I',str(ROOT/'OptiScaler'),str(cpp),'-o',str(binary)]
compiled=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(compiled.stdout+compiled.stderr)
if compiled.returncode:print(compiled.stderr);raise SystemExit(compiled.returncode)
records=[]
for case in ('unknown','pin_failure','compute_list','predication','dispatch_failure','tag_failure','admission_failure','producer_unknown','rotated_output','success','direct_success','direct_unknown'):
    result=subprocess.run([str(binary),case],env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'),capture_output=True,text=True)
    (a.out/(case+'.log')).write_text(result.stdout+result.stderr)
    records.append(dict(case=case,passed=result.returncode==0,exit_code=result.returncode));print(('PASS ' if result.returncode==0 else 'FAIL ')+case,flush=True)
(a.out/'results.json').write_text(json.dumps(dict(cases=records,source_sha256=hashlib.sha256(source.encode()).hexdigest(),
 actual_scope_sha256=hashlib.sha256(scope.encode()).hexdigest(),actual_branch_sha256=hashlib.sha256(branch.encode()).hexdigest(),
 gpu_executed=False,windows_executed=False,simulated_boundaries=['native graphics API','shader transfer','FG tag','central use admission (separately tested)']),indent=2)+'\n')
raise SystemExit(0 if all(r['passed']for r in records)else 1)
