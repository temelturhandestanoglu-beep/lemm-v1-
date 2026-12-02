#!/usr/bin/env python3
"""Execute actual Capture/Dispatch/receipt/clock bodies at scheduled SDK boundaries.

The baseline uses reviewed latency support to isolate the Capture/Present handoff
from the independent input-selection fix. Windows, COM and vendor functions are
boundary doubles. GPU work and real SDK binaries are not executed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
from test_runtime import extract, read_source

HERE=Path(__file__).resolve().parent

def code_for(repo, overlay, support, hooks_source=None):
    sources={}
    def read(name, selected=overlay):
        path=selected/name if selected else repo/name
        if not path.exists():path=repo/name
        text=path.read_text()
        sources[str(path.resolve())]=hashlib.sha256(text.encode()).hexdigest()
        return text
    src=read('OptiScaler/inputs/ExternalNrFfx.cpp')
    if hooks_source:
        hook=hooks_source.read_text()
        sources[str(hooks_source.resolve())]=hashlib.sha256(hook.encode()).hexdigest()
    else:hook=read('OptiScaler/hooks/FG_Hooks.cpp')
    latency=read('OptiScaler/low_latency/LegacyLatency.cpp',support)
    common=read('OptiScaler/low_latency/input/input_common.cpp',support)
    policy=read('OptiScaler/low_latency/LegacyInputPolicy.h',support)
    owned=read('OptiScaler/OwnedMutex.h',support)
    base=read('OptiScaler/framegen/IFGFeature.cpp',support)
    read('OptiScaler/inputs/ExternalNrFfxPolicy.h')
    read('OptiScaler/low_latency/LegacyFrameClock.h',support)
    pre=(HERE/'latency_stubs.h').read_text()
    first=pre.index('struct IUnknown');last=pre.index('template<class T> struct Setting')
    pre=pre[:first]+pre[last:]
    old=extract(pre,'struct IFGFeature')+';'
    pre=pre.replace(old,'')
    pre=pre.replace('static Config* Instance()', 'bool IsFGEnabled()const{return FGEnabled.value;}\n static Config* Instance()')
    pre=pre.replace('uint32_t reflexFrameId=0;', 'uint32_t reflexFrameId=0;\n SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;\n struct{struct{UINT Width=1920,Height=1080;}BufferDesc;}currentSwapchainDesc;')
    pre=pre.replace('uint32_t reflexFrameId=0;', 'uint32_t reflexFrameId=0;\n ID3D12CommandQueue* currentCommandQueue=nullptr;\n struct{bool valid=false;int dxgiColorSpace=0;}outputColorSpace;')
    pre=pre.replace('slept.push_back(id.value_or(0));', 'slept.push_back(id.value_or(0));if(sleepHook)sleepHook(id.value_or(0));')
    macros='#include <cstdint>\n#define LOG_WARN(...) ((void)0)\n#define LOG_ERROR(...) ((void)0)\n'
    owned='\n'.join(line for line in owned.splitlines() if not line.startswith('#include "SysUtils') and line!='#pragma once')
    pre=macros+owned+'\n'+(HERE/'handoff_stubs.h').read_text()+'\n'+pre
    definitions=[]
    for signature in ['void InputCommon::observe_timeline_owner(', 'bool InputCommon::legacy_inputs_compatible(',
                      'API InputCommon::register_call(', 'void InputCommon::set_legacy_input_running(',
                      'LowLatencyInput InputCommon::default_input(', 'InputResult InputCommon::set_sleep_mode(',
                      'InputResult InputCommon::sleep(', 'InputResult InputCommon::set_marker(',
                      'InputResult InputCommon::set_async_marker(', 'void InputCommon::apply_sleep_mode(']:
        if signature in common:definitions.append(extract(common,signature))
    selection=extract(common,'bool InputCommon::update_low_latency_tech(')
    selection=selection[:selection.index('    // The output runs on the active input')]+'    return true;\n}'
    definitions.append(selection)
    latency='\n'.join(line for line in latency.splitlines() if not line.startswith('#include'))
    pre+='\n'+policy.replace('#pragma once','')+'\n'+'\n'.join(definitions)+'\n'+latency
    pre+='\n'+extract(base,'UINT64 IFGFeature::StartNewFrame(')+'\n'
    globals=src[src.index('struct Hold {'):src.index('ComPtr<IUnknown> Identity(')]
    context=extract(src,'struct Context')+';'
    glue=r'''
std::mutex moduleMutex,frameMutex,signalMutex;
thread_local unsigned dispatchDepth=0;
size_t nativeOwners=0, nativeDispatches=0;
struct Module{std::map<ffxContext,Context> contexts;ffxReturnCode_t(*dispatch)(ffxContext*,const ffxDispatchDescHeader*)=nullptr;};
std::array<Module,8> modules;
ComPtr<IUnknown> Identity(IUnknown* object){return {object};}
bool AttachQueue(ID3D12CommandQueue* queue){return queue && queue==gameQueue.Get();}
void Invalidate();void ResetList(ID3D12GraphicsCommandList*);
'''
    signatures=['void Reject(', 'void ReportSkipped(', 'bool ResourceValid(', 'bool ResourceState(',
                'UINT64 BeforeSubmit(', 'void AfterSubmit(', 'UINT64 Capture(', 'bool PreparePresent(',
                'void Invalidate(', 'void ResetList(']
    bodies='\n'.join(extract(src,sig) for sig in signatures if sig in src)
    dispatch_name='DispatchObserved' if 'ffxReturnCode_t DispatchObserved(' in src else 'Dispatch'
    dispatch='template<size_t I> '+extract(src,'ffxReturnCode_t '+dispatch_name+'(').replace('DispatchObserved(', 'Dispatch(')
    modern='SourceFrameTransaction sourceFrames' in globals
    if modern:
        header=read('OptiScaler/inputs/ExternalNrFfx.h')
        scope=extract(header,'class PresentScope')+';\n'+extract(src,'PresentScope::PresentScope(')
    else:
        scope='class PresentScope{public:explicit PresentScope(bool){}bool CanUseFrame()const{return true;}bool LatencyAllowed()const{return true;}};'
    pre+='\nnamespace ExternalNrFfx{\n'+context+'\n'+globals+glue+bodies+dispatch+scope+'\n}\n'
    # Extract the real source-boundary predicates and calls. The unrelated NR,
    # overlays, timing, Streamline and SDK Present implementation are excluded.
    fg=extract(hook,'HRESULT FGHooks::FGPresent(')
    prepare=re.search(r'    if \([^\n]*!ExternalNrFfx::PreparePresent\(\)\)\n        if[^\n]*\n            state.currentFG->Deactivate\(\);',fg)
    if not prepare:raise ValueError('source PreparePresent boundary not found')
    start=re.search(r'    if \([^\n]*\) LegacyLatency::PresentStart\(\);',fg)
    end=re.search(r'    if \([^\n]*\) LegacyLatency::PresentEnd\(result == S_OK\);',fg)
    if not start or not end:raise ValueError('source latency boundary not found')
    declaration='const ExternalNrFfx::PresentScope sourceFrame(willPresent);'
    if modern:
        at=fg.index(declaration)
        if fg[:at].count('{')-fg[:at].count('}')!=1:raise ValueError('PresentScope must have full source Present body lifetime')
        if not at<prepare.start()<start.start()<fg.index('result = o_FGSCPresent')<end.start():
            raise ValueError('source Present boundary order changed')
    pre+='''
std::function<void()> afterReceipt,originalPresent;
HRESULT SourcePresent(HRESULT vendorResult=S_OK){
 bool willPresent=true;auto& state=State::Instance();
 '''+declaration+'\n'+prepare.group(0)+'''
 if(afterReceipt)afterReceipt();
 '''+start.group(0)+'''
 if(originalPresent)originalPresent();
 HRESULT result=vendorResult;
 '''+end.group(0)+'''
 return result;
}
'''
    return pre+MAIN, sources, modern

MAIN=r'''
int main(int argc,char** argv){try{
 using namespace ExternalNrFfx;
 std::string test=argc>1?argv[1]:"";
 ID3D12Device device;ID3D12CommandQueue queue;ID3D12Fence fenceObject;
 ID3D12GraphicsCommandList list,nextList;list.device=nextList.device=&device;
 ID3D12Resource depth,motion,output;depth.device=motion.device=output.device=&device;
 XeFG_Dx12 fg;fg.queue=&queue;State::Instance().currentFG=&fg;
 gameQueue=&queue;queueIdentity=&queue;deviceIdentity=&device;fence=&fenceObject;executionReady=true;
 Context context;context.outputWidth=1920;context.outputHeight=1080;context.device=&device;context.identity=1;
 ffxContext handle=reinterpret_cast<void*>(1);modules[0].contexts[handle]=context;
 static std::atomic<unsigned> forwards{0};
 modules[0].dispatch=[](ffxContext*,const ffxDispatchDescHeader*){++forwards;return FFX_API_RETURN_OK;};
 ffxDispatchDescUpscale desc;desc.commandList=&list;desc.depth.resource=&depth;
 desc.motionVectors.resource=&motion;desc.output.resource=&output;
 const auto dispatch=[&]{check(Dispatch<0>(&handle,&desc)==FFX_API_RETURN_OK,"original FFX return changed");};
 const auto submit=[&]{ID3D12CommandList* lists[]={static_cast<ID3D12GraphicsCommandList*>(desc.commandList)};auto ticket=BeforeSubmit(&queue,1,lists);
  check(ticket!=0,"captured list submission was not observed");AfterSubmit(&queue,ticket);};
 struct Cleanup{~Cleanup(){afterReceipt=nullptr;originalPresent=nullptr;commandDeviceHook=nullptr;sleepHook=nullptr;
  for(auto& hold:holds)hold={};gameQueue.Reset();queueIdentity.Reset();deviceIdentity.Reset();fence.Reset();
  modules[0].contexts.clear();LegacyLatency::Stop();}}cleanup;
 if(test=="replay_after_ring_wrap" || test=="reset_fence_ring_recovery"){
  ID3D12GraphicsCommandList thirdList,fourthList;thirdList.device=fourthList.device=&device;
  struct ReplayCleanup{~ReplayCleanup(){for(auto& h:holds)h={};}} replayCleanup;
  dispatch();submit();const auto firstFence=queue.signaled;fenceObject.completed=firstFence;SourcePresent();
  for(auto* next:{&nextList,&thirdList}){
   desc.commandList=next;dispatch();submit();fenceObject.completed=queue.signaled;SourcePresent();
  }
  desc.commandList=&fourthList;dispatch();
  check(fg.FrameCount()==3 && fg.tags==6,"fence-complete ring reused a recording without Reset");
  check(holds[1].listIdentity.Get()==&list,"old executable recording lost identity tracking");
  if(test=="replay_after_ring_wrap"){
   ID3D12CommandList* replay[]={&list};BeforeSubmit(&queue,1,replay);
   check(unsafeSubmission.Blocked(),"replayed old recording was not rejected and pinned");
   check(!holds[1].lease.Reusable(UINT64_MAX),"unsafe replay released its retained lease");
  }else{
   ResetList(&list);SourcePresent();fenceObject.completed=firstFence-1;dispatch();
   check(fg.FrameCount()==3,"Reset alone reused an in-flight recording");
   SourcePresent();fenceObject.completed=queue.signaled;dispatch();
   check(fg.FrameCount()==4 && fg.tags==8,"Reset plus real fence did not recover ring capture");
   check(holds[1].listIdentity.Get()==&fourthList,"retired ring slot failed to track its new recording");
  }
 }else if(test=="latency_unavailable_recovers_without_reset"){
  // Regression: a preparation failure appended no FG commands, so it must not
  // require the game's command list to Execute/Reset before a later frame works.
  Config::Instance()->FN_ForceReflex.value=ForceReflex::ForceDisable;
  dispatch();SourcePresent();
  check(fg.FrameCount()==0 && fg.tags==0,"unavailable latency recorded FG work");
  Config::Instance()->FN_ForceReflex.value=ForceReflex::Auto;
  dispatch();
  check(fg.FrameCount()==1 && fg.tags==2,"no-op latency failure stranded the capture slot");
  submit();sourceThread=202;check(SourcePresent()==S_OK,"recovered source Present failed");
  check(lastPresentedSerial!=0,"recovered guides were not accepted for source Present");
  check(forwards==2,"latency rejection changed original FFX forwarding");
 }else if(test=="present_during_prepare_recovers_without_reset"){
  Event sleeping,resume,finished;
  sleepHook=[&](uint32_t id){if(id==1){sleeping.Signal();resume.Wait();}};
  auto worker=std::async(std::launch::async,[&]{sourceThread=101;dispatch();finished.Signal();});
  sleeping.Wait();afterReceipt=[&]{resume.Signal();finished.Wait();};
  sourceThread=202;SourcePresent();afterReceipt=nullptr;worker.get();sleepHook=nullptr;
  sourceThread=101;dispatch();
  check(fg.FrameCount()==1 && fg.tags==2,"cancelled latency preparation stranded the capture slot");
  check(forwards==2,"cancelled preparation changed original FFX forwarding");
 }else if(test=="fg_lock_unavailable_recovers_without_reset"){
  fg.Mutex.lock(990);
  dispatch();fg.Mutex.unlockThis(990);SourcePresent();
  check(fg.FrameCount()==0 && fg.tags==0,"busy FG state recorded work");
  dispatch();
  check(fg.FrameCount()==1 && fg.tags==2,"pre-record FG lock rejection stranded the capture slot");
 }else if(test=="failed_tags_keep_recorded_resources"){
  fg.failResourceTags=true;dispatch();
  check(fg.tags==2,"fixture did not reach potentially recorded vendor Tag failures");
  const int slot=1;
  SourcePresent();
  check(!holds[slot].lease.Reusable(UINT64_MAX) && depth.refs>1 && fg.copyDepth.refs>1,
        "failed Tag/Present discarded resources from a recorded list");
  ID3D12CommandList* lists[]={&list};const auto ticket=BeforeSubmit(&queue,1,lists);
  check(ticket!=0,"failed Tag lost later submission tracking");
  ResetList(&list);
  check(!holds[slot].lease.Reusable(UINT64_MAX) && fg.copyDepth.refs>1,
        "Reset released submitted copies before Signal was queued");
  AfterSubmit(&queue,ticket);
  check(!holds[slot].lease.Reusable(0) && holds[slot].lease.Reusable(queue.signaled),
        "recorded Tag failure did not retire against its own queue fence");
 }else if(test=="capture_during_present"){
  dispatch();check(fg.FrameCount()==1 && fg.LatencyFrameId(1)==1,"initial capture did not bind real frame ID");submit();
  bool untouched=false;
  originalPresent=[&]{desc.commandList=&nextList;std::thread worker([&]{sourceThread=101;dispatch();});worker.join();
   untouched=fg.FrameCount()==1 && fg.evaluations==1 && fg.tags==2;};
  sourceThread=202;auto hr=SourcePresent();originalPresent=nullptr;
  check(hr==S_OK,"source Present HRESULT changed");
  check(untouched,"Capture N+1 changed FG state before Present N / PresentEnd completed");
  check(LegacyLatency::FrameId()==2,"source Present did not advance real clock once");
  sourceThread=101;ResetList(&nextList);fenceObject.completed=queue.signaled;dispatch();
  check(fg.FrameCount()==2 && fg.LatencyFrameId(2)==2,"following capture did not bind new shared ID");
  check(forwards==3,"skipped capture failed to forward original FFX call");
 }else if(test=="present_during_prepare"){
  Event sleeping,resume,finished;
  sleepHook=[&](uint32_t id){if(id==1){sleeping.Signal();resume.Wait();}};
  auto worker=std::async(std::launch::async,[&]{sourceThread=101;dispatch();finished.Signal();});
  sleeping.Wait();
  afterReceipt=[&]{resume.Signal();finished.Wait();};
  sourceThread=202;auto hr=SourcePresent();afterReceipt=nullptr;worker.get();sleepHook=nullptr;
  check(hr==S_OK,"source Present HRESULT changed during latency preparation");
  check(fg.FrameCount()==0 && fg.evaluations==0 && fg.tags==0,
   "Capture resumed stale after Present consumed its preparation");
  check(forwards==1,"cancelled capture failed to forward original FFX call");
 }else if(test=="pending_frame_prevalidation"){
  dispatch();submit();check(fg.LatencyFrameId(1)==1,"first shared ID missing");
  desc.commandList=&nextList;
  Event validating,resume;
  commandDeviceHook=[&]{validating.Signal();resume.Wait();};
  auto worker=std::async(std::launch::async,[&]{sourceThread=101;dispatch();});
  validating.Wait();sourceThread=202;auto hr=SourcePresent();
  const auto afterPresentId=LegacyLatency::FrameId();
  resume.Signal();worker.get();commandDeviceHook=nullptr;
  check(hr==S_OK,"source Present HRESULT changed during unrelated prevalidation");
  check(afterPresentId==2,"unadmitted Capture suppressed ready frame's PresentEnd and clock advance");
  // B was cancelled before appending FG commands. Its engine dispatch still
  // forwards, but its submission must not acquire a synthetic resource lease.
  ID3D12CommandList* skippedLists[]={&nextList};
  check(BeforeSubmit(&queue,1,skippedLists)==0,"no-op cancelled capture retained a GPU lease");
  SourcePresent();
  sourceThread=101;ResetList(&nextList);fenceObject.completed=queue.signaled;
  const auto priorFrames=fg.FrameCount();dispatch();
  check(fg.FrameCount()==priorFrames+1,"capture did not recover after stale recording retired");
  const auto recoveredId=fg.LatencyFrameId(fg.FrameCount());
  check(recoveredId>1 && recoveredId==LegacyLatency::FrameId(),"recovered capture failed to bind fresh shared latency ID");
 }else throw std::runtime_error("unknown handoff case");
 std::cout<<"PASS "<<test<<" frames="<<fg.FrameCount()<<" evaluations="<<fg.evaluations<<" tags="<<fg.tags
          <<" bound_id="<<fg.LatencyFrameId(fg.FrameCount())<<"\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--overlay',type=Path,required=True);p.add_argument('--support-overlay',type=Path,required=True)
    p.add_argument('--hooks-source',type=Path,help='optional exact baseline FG_Hooks.cpp; avoids a patched repo fallback')
    p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    code,sources,modern=code_for(a.repo,a.overlay,a.support_overlay,a.hooks_source)
    cpp=a.out/'handoff.cpp';cpp.write_text(code);binary=a.out/'handoff'
    include=[]
    for root in [a.overlay,a.support_overlay,a.repo]:
        for sub in ['OptiScaler/inputs','OptiScaler/low_latency']:include+=['-I'+str(root/sub)]
    cmd=['g++','-include','chrono','-include',str(HERE.parents[1]/'OptiScaler/framegen/FgWarningLimiter.h'),'-std=c++20','-pthread','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all',*include,str(cpp),'-o',str(binary)]
    build=subprocess.run(cmd,capture_output=True,text=True);(a.out/'build.log').write_text(build.stdout+build.stderr)
    if build.returncode:print(build.stderr);return build.returncode
    results=[]
    for case in ['replay_after_ring_wrap','reset_fence_ring_recovery','latency_unavailable_recovers_without_reset','present_during_prepare_recovers_without_reset',
                 'fg_lock_unavailable_recovers_without_reset',
                 'failed_tags_keep_recorded_resources',
                 'capture_during_present','present_during_prepare','pending_frame_prevalidation']:
        try:
            r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=8)
            result={'case':case,'passed':r.returncode==0,'returncode':r.returncode,'output':r.stdout+r.stderr}
        except subprocess.TimeoutExpired as e:
            result={'case':case,'passed':False,'returncode':None,'output':'TIMEOUT: '+str(e)}
        results.append(result);print(result['output'],end='' if result['output'].endswith('\n') else '\n')
    report={'actual_capture_executed':True,'actual_start_new_frame_executed':True,'actual_clock_executed':True,
            'source_present_boundary':'production scope and predicates; unrelated graphics work excluded',
            'gpu_tested':False,'vendor_executed':False,'transaction_scope_present':modern,'sources':sources,
            'executed_source_sha256':hashlib.sha256(code.encode()).hexdigest(),'build_command':cmd,'cases':results}
    report['harness_files']={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
                             for path in [Path(__file__).resolve(),HERE/'handoff_stubs.h',HERE/'latency_stubs.h',HERE/'test_runtime.py']}
    freeze=HERE/'evidence/production-freeze.json'
    if modern and freeze.exists():
        frozen=json.loads(freeze.read_text())
        checked={name:sources.get(str((a.overlay/name).resolve()))==digest
                 for name,digest in frozen['files'].items()
                 if str((a.overlay/name).resolve()) in sources}
        report['production_freeze']={'revision':frozen.get('revision'),'sha256':hashlib.sha256(freeze.read_bytes()).hexdigest(),
                                      'matching_extracted_sources':checked}
        if not all(checked.values()):raise RuntimeError('extracted source differs from production freeze')
    (a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(any(not r['passed'] for r in results))
if __name__=='__main__':sys.exit(main())
