#!/usr/bin/env python3
"""Actual expansion -> between vendor callback -> AMD Execute reentry.

Models a vendor dispatch that synchronously submits a distinct native batch from
inside the logical between callback. This is an explicit CPU boundary, not proof
of an unavailable Windows vendor stack. Real production ExecuteExpanded, AMD
Execute, ExecuteBatch and physical submission bodies run with native D3D mocked.
A watchdog rejects recursive lock stalls. Native work must be forwarded once.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

AMD_BOUNDARY = r'''

#define LOG_WARN(...) ((void)0)
#define STDMETHODCALLTYPE
namespace DlssNr::Submission::Hooks {
using ::ExecuteExpanded; using ::BatchNotifications; using ::LogicalUseSubmission103;
using ::BetweenState; using ::GetBetween; using ::g_executeMu;
inline bool expand=true; inline bool ExpandEnabled(){return expand;}
}
namespace DlssNr::Backend {
struct Host {
 void Submitting(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){}
 void Submitted(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){}
 int PendingListIndex(UINT,ID3D12CommandList*const*){return -1;}
};
}
namespace AmdActual {
using Host=DlssNr::Backend::Host;
inline std::atomic<Host*> backend{},mochiBackend{},danielBackend{},preSrSubmissions{},postLut{},foveation{};
inline Host* person=nullptr;
inline std::mutex frameMutex,observedMutex;
inline std::set<ID3D12CommandList*> observedLists;
inline std::atomic<bool> amdNotifications{true};
inline PFN_ExecuteCommandLists executeOriginal=original;
inline bool Exiting(){return false;} inline void PollNrRetirement(){}
inline void Message(const char*){}
struct Awaiting {ID3D12GraphicsCommandList* MatchAndRemove(UINT,ID3D12CommandList*const*){return nullptr;}};
struct Confirmed {void Set(ID3D12CommandQueue*){}};
inline Awaiting s_awaitingTracker;inline Confirmed s_confirmedRenderQueue;
// @AMD_BODIES@
}
'''

MAIN = r'''

static std::atomic<bool> finished=false;
static std::atomic<unsigned> vendorEntered=0,vendorReturned=0;
struct DispatchBoundary {ID3D12CommandQueue* queue;ID3D12CommandList* list;};
static void BetweenDispatch(ID3D12CommandQueue* outer,ID3D12CommandList*,void* p){
 // The real AmdBridge submit callback holds frameMutex here. RecordOwned's
 // state/API locks are recursive in BOTH versions and are not changed here.
 std::lock_guard frame(AmdActual::frameMutex);
 DlssNr::Submission::LogicalExecuteScope logical;
 auto* v=static_cast<DispatchBoundary*>(p);
 assert(!Dx12SceneDepth::physicalDepth&&!Dx12SceneDepth::forwardingNative&&!Dx12SceneDepth::internalDepth);
 assert(!PhysicalSubmissionScope104::Contains(v->queue,1,&v->list));
 assert(DlssNr::Submission::InsideLogicalExecute());
 assert(outer);
 ++vendorEntered;
 // Explicit modeled vendor boundary: synchronous native queue Execute during
 // s.dispatch. From this point both Amd Execute and ExecuteBatch are actual.
 AmdActual::Execute(v->queue,1,&v->list);
 ++vendorReturned;
}
int main(int argc,char** argv){
 assert(argc==2);std::string mode=argv[1];
 ID3D12CommandQueue queue(&TestDevice103()),other(&TestDevice103());
 ID3D12CommandList game,native,proxy;ILogicalCommandList logical,vendorLogical;
 game.logical=&logical;logical.native=nullptr;
 proxy.logical=&vendorLogical;vendorLogical.native=&native;
 DispatchBoundary vendor{mode=="other-queue"?&other:&queue,mode=="vendor-proxy"?&proxy:&native};
 std::thread watchdog([]{
  const auto until=std::chrono::steady_clock::now()+std::chrono::milliseconds(750);
  while(!finished&&std::chrono::steady_clock::now()<until)std::this_thread::yield();
  if(!finished){std::fprintf(stderr,"DEADLOCK: vendorEntered=%u vendorReturned=%u nativeCalls=%d\n",
   vendorEntered.load(),vendorReturned.load(),realCalls);std::fflush(stderr);std::_Exit(104);}
 });
 ID3D12CommandList* list=&game;
 ExecuteExpanded(&queue,1,&list,BetweenDispatch,&vendor,original);
 finished=true;watchdog.join();
 assert(vendorEntered==1&&vendorReturned==1&&logical.executed==1&&realCalls==1);
 assert(lastQueue==vendor.queue&&lastLists.size()==1&&lastLists[0]==&native);
 assert(g_submissionFailures==0);
 std::puts("PASS: actual expansion -> between vendor boundary -> actual AMD Execute/ExecuteBatch -> native once; recursive gate completed");
}
'''

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1],
                        help='Source checkout; default is this test repository.')
    args=parser.parse_args();root=args.source.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(root/'tests'))
    from test_submission_owner104 import function
    paths={
        'prefix':'tests/xefg_streamline_input_140_submission.inc',
        'hooks':'OptiScaler/dlssnr/submission/SubmissionHooks.h',
        'amd':'OptiScaler/dlssnr/amd/AmdBridge.cpp',
        'depth':'OptiScaler/dlssnr/amd/DepthSubmission.h',
        'tls':'OptiScaler/dlssnr/submission/SubmissionTls.h'}
    loaded={key:(root/path).read_text() for key,path in paths.items()}
    prefix=loaded['prefix'].split('int main(){',1)[0]
    prefix=prefix.replace('#include <vector>','#include <vector>\n#include <set>\n#include <cstdio>\n#include <cstdlib>')
    depth=loaded['depth']
    physical=function(depth,'inline void PhysicalExecute(')
    temporal=function(depth,'class TemporalPhysicalScope104')
    prefix=prefix.replace('PRODUCTION_TEMPORAL_PHYSICAL_SCOPE',temporal+';')
    prefix=prefix.replace('PRODUCTION_PHYSICAL_EXECUTE',physical)
    hooks,amd=loaded['hooks'],loaded['amd']
    signatures=['inline slxefg::RecordingBook::Batch CaptureSlSubmission(',
        'inline void CompleteSlSubmission(','struct LogicalUseSubmission103',
        'inline void ExecuteExpanded(','inline void WINAPI hkExecuteCommandLists(']
    extracted=[function(hooks,sig) for sig in signatures]
    bodies='\n'.join(extracted).replace('inline void ExecuteExpanded(',';\ninline void ExecuteExpanded(',1)
    mutex=next(line for line in hooks.splitlines() if line.startswith('inline ') and ' g_executeMu' in line).replace('inline ','',1)
    text=re.sub(r'std::(?:recursive_)?mutex\s*&?\s*g_executeMu[^;]*;',lambda _:mutex,prefix)
    text=text.replace('PRODUCTION_BODIES',bodies)
    amd_sigs=['void ExecuteBatch(','void STDMETHODCALLTYPE Execute(']
    amd_bodies=[function(amd,sig) for sig in amd_sigs]
    text+=AMD_BOUNDARY.replace('// @AMD_BODIES@','\n'.join(amd_bodies))+MAIN
    cpp,exe=out/'probe.cpp',out/'probe';cpp.write_text(text)
    compile_cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-pthread',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie',
        '-I'+str(root/'tests/sl_native103_shims'),'-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)]
    commands=[('compile',compile_cmd)]+[(mode,[str(exe),mode]) for mode in ['same-queue','other-queue','vendor-proxy']]
    results=[]
    for name,command in commands:
        try:
            run=subprocess.run(command,capture_output=True,text=True,timeout=60 if name=='compile' else 5,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            code,output=run.returncode,run.stdout+run.stderr
        except subprocess.TimeoutExpired:
            code,output=124,'Test exceeded bounded execution timeout.\n'
        (out/f'{name}.log').write_text(output)
        results.append(dict(name=name,command=command,exit_code=code))
        print(name,code,output.strip(),flush=True)
        if name=='compile' and code:break
    passed=len(results)==len(commands) and all(r['exit_code']==0 for r in results)
    report=dict(passed=passed,results=results,
        source_sha256={paths[key]:hashlib.sha256(value.encode()).hexdigest() for key,value in loaded.items()},
        actual_body_sha256={sig:hashlib.sha256(value.encode()).hexdigest() for sig,value in
            zip(signatures+amd_sigs+['inline void PhysicalExecute(','class TemporalPhysicalScope104'],extracted+amd_bodies+[physical,temporal])},
        scope='Actual expansion, AMD hook entry and batch routing, physical submission and shared gate; explicit logical facade/native D3D/vendor Dispatch boundaries; CPU only; no observed Windows throw-site attribution')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not passed)


if __name__=='__main__':raise SystemExit(main())
