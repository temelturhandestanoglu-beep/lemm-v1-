#!/usr/bin/env python3
"""Actual production physical/logical submission wrappers and real use registry."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];a.out.mkdir(parents=True,exist_ok=True)
def function(text,signature):
 start=text.index(signature);i=text.index('{',start);depth=1;end=i+1
 while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]
hooks=root/'OptiScaler/dlssnr/submission/SubmissionHooks.h'
physical=root/'OptiScaler/dlssnr/amd/DepthSubmission.h'
h=hooks.read_text();d=physical.read_text()
bodies='\n'.join(function(h,sig) for sig in ['inline slxefg::RecordingBook::Batch CaptureSlSubmission(',
 'inline void CompleteSlSubmission(', 'inline void ExecuteExpanded(', 'inline void WINAPI hkExecuteCommandLists('])
bodies=bodies.replace('inline void ExecuteExpanded(',function(h,'struct LogicalUseSubmission103')+';\ninline void ExecuteExpanded(',1)
prefix=(root/'tests/xefg_streamline_input_140_submission.inc').read_text().split('int main(){',1)[0]
prefix=prefix.replace('PRODUCTION_BODIES',bodies).replace('PRODUCTION_PHYSICAL_EXECUTE',function(d,'inline void PhysicalExecute('))
prefix=prefix.replace('PRODUCTION_TEMPORAL_PHYSICAL_SCOPE',function(d,'class TemporalPhysicalScope104')+';')
cases=r'''
std::function<void()> insideRaw;
void rawUse(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){original(q,n,lists);if(insideRaw)insideRaw();}
int main(int argc,char** argv){
 assert(argc==2);const std::string mode=argv[1];using namespace FrameLifecycle::Dx12;
 auto& book=Uses();ID3D12CommandQueue queue(&TestDevice103());ID3D12CommandList native,proxy;
 ILogicalCommandList logical;logical.native=&native;proxy.logical=&logical;
 auto* resource=new ID3D12Resource; // unproven cases deliberately stay retained until process teardown
 auto id=reinterpret_cast<uintptr_t>(&native);bool logicalCase=mode=="proxy-replay"||mode=="split-failure";
 if(logicalCase)id=reinterpret_cast<uintptr_t>(&proxy);
 auto generation=book.Open(id,logicalCase);assert(generation&&book.KeepBatch(id,generation,{resource}));
 auto token=book.CaptureRecording(id,generation);assert(token&&resource->refs==2);
 ID3D12CommandList* list=logicalCase?&proxy:&native;
 bool uncertain=false;
 if(mode=="large-compute"){
  queue.type=1;std::vector<ID3D12CommandList*> batch(1024,nullptr);batch.back()=&native;
  Dx12SceneDepth::PhysicalExecute(&queue,batch.size(),batch.data(),rawUse);assert(realCalls==1&&listCount==1024);
 }else if(mode=="proxy-replay"){
  for(int i=0;i<3;++i)ExecuteExpanded(&queue,1,&list,nullptr,nullptr,rawUse);
  assert(realCalls==3&&token->executions==3&&resource->refs==2);
 }else if(mode=="reset-during-physical"){
  insideRaw=[&]{book.Reset(id);assert(resource->refs==2);};
  Dx12SceneDepth::PhysicalExecute(&queue,1,&list,rawUse);insideRaw={};
 }else if(mode=="split-failure"){
  logical.native=nullptr;logical.fail=true;ExecuteExpanded(&queue,1,&list,nullptr,nullptr,rawUse);
  assert(g_submissionFailures==1&&token->unknown);uncertain=true;
 }else if(mode=="raw-exception"){
  insideRaw=[] {throw 7;};bool thrown=false;
  try{Dx12SceneDepth::PhysicalExecute(&queue,1,&list,rawUse);}catch(int){thrown=true;}
  insideRaw={};assert(thrown&&token->unknown);uncertain=true;
 }else if(mode=="failed-signal"){
  queue.failSignal=true;Dx12SceneDepth::PhysicalExecute(&queue,1,&list,rawUse);
  assert(token->signalUnknownCount==1&&!token->unknown);uncertain=true;
 }else if(mode=="physical-forward"){
  Dx12SceneDepth::SubmissionBook::physicalOrder=[](ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,Dx12SceneDepth::RawExecute raw){
   ++Dx12SceneDepth::physicalDepth;Dx12SceneDepth::SubmissionBook::physicalOrder=nullptr;
   Dx12SceneDepth::PhysicalExecute(q,n,lists,raw);--Dx12SceneDepth::physicalDepth;
  };
  Dx12SceneDepth::PhysicalExecute(&queue,1,&list,rawUse);assert(realCalls==1&&token->executions==1);
 }else if(mode=="native-replay"){
  for(int i=0;i<3;++i)Dx12SceneDepth::PhysicalExecute(&queue,1,&list,rawUse);
  assert(token->executions==3&&realCalls==3);
 }else return 2;
 assert(token->issued&&token->pending==0);book.Reset(id);CompleteTestGpu103();book.Collect();
 assert(book.WaitForRetirement(1000));assert(resource->refs==(uncertain?2:1));
 if(!uncertain){assert(book.NativeReleasesComplete(token)&&book.CompletedExecution(token));delete resource;}
}
'''
cpp=a.out/'submission.cpp';exe=a.out/'submission';cpp.write_text(prefix+cases)
names=['large-compute','proxy-replay','reset-during-physical','split-failure','raw-exception','failed-signal','physical-forward','native-replay']
commands=[('compile',['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-pthread','-fsanitize=address,undefined',
 '-fno-sanitize-recover=all','-no-pie','-I'+str(root/'tests/sl_native103_shims'),'-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)])]
commands += [(name,[str(exe),name]) for name in names]
results=[]
for name,command in commands:
 r=subprocess.run(command,capture_output=True,text=True,timeout=45);(a.out/(name+'.log')).write_text(r.stdout+r.stderr)
 print(name,r.returncode,r.stdout+r.stderr);results.append(dict(name=name,command=command,exit_code=r.returncode))
 if name=='compile' and r.returncode:break
ok=len(results)==len(commands) and all(x['exit_code']==0 for x in results)
(a.out/'results.json').write_text(json.dumps(dict(passed=ok,cases=len(names),results=results,
 scope='Actual physical/logical hook and bounded use registry; CPU D3D/SDK/Detours boundaries, no native GPU',
 source_sha256={str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in [hooks,physical,root/'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc']}),indent=2)+'\n')
raise SystemExit(not ok)
