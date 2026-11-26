#!/usr/bin/env python3
"""Run production submission functions with modeled D3D/COM boundaries.

The real use registry and real hook function bodies execute on the CPU. Native
Execute/Signal boundaries are controllable; this makes no Windows/GPU claim.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def function(text, signature):
    start = text.index(signature)
    pos = text.index('{', start)
    depth, end = 1, pos + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


CASES = ["physical-forward", "physical-copied-array", "nested-list", "nested-queue",
         "passive-forward", "expanded-forward", "expanded-distinct", "ordered-distinct", "exception-recovery"]
MAIN = r'''
std::function<void(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*)> duringRaw;
ID3D12CommandList* orderedNested104=nullptr;
void raw104(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){
 original(q,n,lists);if(duringRaw)duringRaw(q,n,lists);
}
int observers104=0,after104=0;
const ExecuteObserver observer104{
 [](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*)->UINT64{++observers104;return observers104;},
 [](ID3D12CommandQueue*,UINT64){++after104;}};
int main(int argc,char** argv){
 assert(argc==2);const std::string mode=argv[1];using namespace FrameLifecycle::Dx12;
 auto& uses=Uses();ID3D12CommandQueue queue(&TestDevice103()),other(&TestDevice103());
 ID3D12CommandList first,second,proxy,otherProxy;
 ILogicalCommandList logical,otherLogical;logical.native=&first;otherLogical.native=&second;
 proxy.logical=&logical;otherProxy.logical=&otherLogical;
 auto* resource=new ID3D12Resource;auto* nestedResource=new ID3D12Resource;
 const bool logicalMode=mode=="expanded-forward"||mode=="expanded-distinct";
 const auto id=reinterpret_cast<uintptr_t>(logicalMode?&proxy:&first);
 const auto secondId=reinterpret_cast<uintptr_t>(logicalMode?&otherProxy:&second);
 const auto gen=uses.Open(id,logicalMode),secondGen=uses.Open(secondId,logicalMode);
 assert(gen&&secondGen&&uses.KeepBatch(id,gen,{resource})&&uses.KeepBatch(secondId,secondGen,{nestedResource}));
 auto token=uses.CaptureRecording(id,gen),nested=uses.CaptureRecording(secondId,secondGen);
 ID3D12CommandList* input=logicalMode?&proxy:&first;
 if(mode=="physical-forward"||mode=="physical-copied-array"){
  static bool copy=false;copy=mode=="physical-copied-array";
  Dx12SceneDepth::SubmissionBook::physicalOrder=[](ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,Dx12SceneDepth::RawExecute raw){
   Dx12SceneDepth::SubmissionBook::physicalOrder=nullptr;
   std::vector<ID3D12CommandList*> forwarded(lists,lists+n);
   Dx12SceneDepth::PhysicalExecute(q,n,copy?forwarded.data():lists,raw);
  };
  Dx12SceneDepth::PhysicalExecute(&queue,1,&input,raw104);
  assert(realCalls==1&&token->executions==1&&queue.signals==1);
 }else if(mode=="ordered-distinct"){
  orderedNested104=&second;
  Dx12SceneDepth::SubmissionBook::physicalOrder=[](ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,Dx12SceneDepth::RawExecute raw){
   Dx12SceneDepth::SubmissionBook::physicalOrder=nullptr;
   // The observer forwards its inherited raw callback into a distinct nested submission.
   Dx12SceneDepth::PhysicalExecute(q,1,&orderedNested104,raw);
   raw(q,n,lists);
  };
  Dx12SceneDepth::PhysicalExecute(&queue,1,&input,raw104);
  assert(realCalls==2&&token->executions==1&&nested->executions==1&&queue.signals==2);
 }else if(mode=="nested-list"||mode=="nested-queue"){
  duringRaw=[&](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){
   auto saved=std::move(duringRaw);duringRaw={};
   ++Dx12SceneDepth::physicalDepth;
   ID3D12CommandList* inner=mode=="nested-list"?&second:&first;
   Dx12SceneDepth::PhysicalExecute(mode=="nested-list"?&queue:&other,1,&inner,raw104);
   --Dx12SceneDepth::physicalDepth;
  };
  Dx12SceneDepth::PhysicalExecute(&queue,1,&input,raw104);
  assert(realCalls==2);
  if(mode=="nested-list")assert(token->executions==1&&nested->executions==1&&queue.signals==2);
  else assert(token->executions==2&&queue.signals==1&&other.signals==1);
 }else if(mode=="passive-forward"){
  g_executeObserver=&observer104;
  o_ExecuteCommandLists=[](ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){
   o_ExecuteCommandLists=original;hkExecuteCommandLists(q,n,lists);
  };
  hkExecuteCommandLists(&queue,1,&input);
  assert(realCalls==1&&token->executions==1&&observers104==1&&after104==1&&queue.signals==1);
 }else if(mode=="expanded-forward"){
  auto forward=[](ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){
   ExecuteExpanded(q,n,lists,nullptr,nullptr,original);
  };
  ExecuteExpanded(&queue,1,&input,nullptr,nullptr,forward);
  assert(realCalls==1&&token->executions==1&&g_unsplitProxySubmissions==1);
 }else if(mode=="expanded-distinct"){
  duringRaw=[&](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){
   auto saved=std::move(duringRaw);duringRaw={};ID3D12CommandList* inner=&otherProxy;
   ExecuteExpanded(&queue,1,&inner,nullptr,nullptr,raw104);
  };
  ExecuteExpanded(&queue,1,&input,nullptr,nullptr,raw104);
  assert(realCalls==2&&token->executions==1&&nested->executions==1&&g_unsplitProxySubmissions==2);
 }else if(mode=="exception-recovery"){
  duringRaw=[](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*){throw 104;};
  bool caught=false;try{Dx12SceneDepth::PhysicalExecute(&queue,1,&input,raw104);}catch(int){caught=true;}
  assert(caught&&token->unknown);duringRaw={};ID3D12CommandList* inner=&second;
  Dx12SceneDepth::PhysicalExecute(&queue,1,&inner,raw104);assert(nested->executions==1);
 }else return 2;
 assert(token->pending==0&&nested->pending==0);
 uses.Reset(id);uses.Reset(secondId);
 // Reset does not cancel queued GPU work: neither resource may release early.
 if(token->issued&&!token->unknown)assert(resource->refs==2);
 if(nested->issued)assert(nestedResource->refs==2);
 CompleteTestGpu103();uses.Collect();assert(uses.WaitForRetirement(1000));
 assert(nestedResource->refs==1);delete nestedResource;
 if(!token->unknown){assert(resource->refs==1);delete resource;}
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True, type=Path)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    a.out.mkdir(parents=True, exist_ok=True)
    hooks = root / 'OptiScaler/dlssnr/submission/SubmissionHooks.h'
    physical = root / 'OptiScaler/dlssnr/amd/DepthSubmission.h'
    tls = root / 'OptiScaler/dlssnr/submission/SubmissionTls.h'
    h, d = hooks.read_text(), physical.read_text()
    bodies = '\n'.join(function(h, sig) for sig in [
        'inline slxefg::RecordingBook::Batch CaptureSlSubmission(',
        'inline void CompleteSlSubmission(', 'struct LogicalUseSubmission103',
        'inline void ExecuteExpanded(', 'inline void WINAPI hkExecuteCommandLists('])
    bodies = bodies.replace('inline void ExecuteExpanded(', ';\ninline void ExecuteExpanded(', 1)
    prefix = (root / 'tests/xefg_streamline_input_140_submission.inc').read_text().split('int main(){', 1)[0]
    mutex = next(line for line in h.splitlines() if line.startswith('inline ') and ' g_executeMu' in line).replace('inline ', '', 1)
    prefix = re.sub(r'std::(?:recursive_)?mutex\s*&?\s*g_executeMu[^;]*;', lambda _: mutex, prefix)
    prefix = prefix.replace('PRODUCTION_BODIES', bodies).replace('PRODUCTION_PHYSICAL_EXECUTE', function(d, 'inline void PhysicalExecute('))
    prefix = prefix.replace('PRODUCTION_TEMPORAL_PHYSICAL_SCOPE', function(d, 'class TemporalPhysicalScope104')+';')
    cpp, exe = a.out / 'submission.cpp', a.out / 'submission'
    cpp.write_text(prefix + MAIN)
    commands = [('compile', ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-pthread',
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie',
        '-I'+str(root / 'tests/sl_native103_shims'), '-I'+str(root), '-I'+str(root / 'OptiScaler'), str(cpp), '-o', str(exe)])]
    commands += [(name, [str(exe), name]) for name in CASES]
    results = []
    for name, cmd in commands:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=45 if name=='compile' else 5,
                               env={**os.environ, 'ASAN_OPTIONS':'detect_leaks=0'})
            code, output = r.returncode, r.stdout+r.stderr
        except subprocess.TimeoutExpired:
            code, output = 124, 'Execution deadlocked/timed out after 5 seconds.\n'
        (a.out / (name+'.log')).write_text(output)
        print(name, code, output.strip())
        results.append(dict(name=name, command=cmd, exit_code=code))
        if name=='compile' and code:
            break
    passed = len(results)==len(commands) and all(r['exit_code']==0 for r in results)
    (a.out / 'results.json').write_text(json.dumps(dict(passed=passed, results=results,
        scope='Unmodified production physical/logical entry bodies, submission identity and real GPU-use registry; modeled native D3D/COM/Signal and untagged temporal adapter boundaries; no Windows/GPU execution',
        source_sha256={str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in [hooks, physical, tls]}), indent=2)+'\n')
    return int(not passed)


if __name__=='__main__':
    raise SystemExit(main())
