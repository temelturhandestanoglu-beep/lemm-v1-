#!/usr/bin/env python3
"""Behavioral source-boundary tests; fake only Windows/COM/vendor output operations.

The actual LegacyLatency implementation, FrameClock header and InputCommon
registration/selection/marker bodies execute. Output creation is excluded after
the selection boundary because the test already supplies an initialized output.
Each case has a fresh process; no reset hooks are added to production singletons.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

def extract(text, signature):
    start=text.index(signature)
    left=text.index('{',start)
    depth=1; end=left+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}')
        end+=1
    return text[start:end]

def read_source(repo,overlay,name):
    candidate=overlay/name if overlay else repo/name
    return candidate.read_text() if candidate.exists() else (repo/name).read_text()

def build_latency(repo, overlay, output):
    src=read_source(repo,overlay,'OptiScaler/low_latency/input/input_common.cpp')
    legacy=read_source(repo,overlay,'OptiScaler/low_latency/LegacyLatency.cpp')
    definitions=[]
    for signature in ['void InputCommon::observe_timeline_owner(',
                      'bool InputCommon::legacy_inputs_compatible(',
                      'API InputCommon::register_call(',
                      'void InputCommon::set_legacy_input_running(',
                      'LowLatencyInput InputCommon::default_input(',
                      'InputResult InputCommon::set_sleep_mode(',
                      'InputResult InputCommon::sleep(',
                      'InputResult InputCommon::set_marker(',
                      'InputResult InputCommon::set_async_marker(',
                      'void InputCommon::apply_sleep_mode(']:
        if signature in src:
            definitions.append(extract(src,signature))
    selection=extract(src,'bool InputCommon::update_low_latency_tech(')
    selection=selection[:selection.index('    // The output runs on the active input')]+"    return true;\n}"
    definitions.append(selection)
    pre=(Path(__file__).parent/'latency_stubs.h').read_text()
    policy=read_source(repo,overlay,'OptiScaler/low_latency/LegacyInputPolicy.h').replace('#pragma once','')
    legacy='\n'.join(line for line in legacy.splitlines() if not line.startswith('#include'))
    main=r'''
int main(int argc,char**argv){try {
 const std::string test=argc>1?argv[1]:"";
 ID3D12Device device;IFGFeature fg;State::Instance().currentFG=&fg;
 InputContext anti{LowLatencyInput::AntiLag2,false,true,InputMarkerMode::SimStartOnly,API::DX12};
 InputContext real{LowLatencyInput::Reflex,false,false,InputMarkerMode::FullMarkers,API::DX12};
 if(test=="start_with_antilag"||test=="temporary_registration"||test=="sleep_mode"){
  InputCommon::register_call(anti,&device);
  LegacyLatency::Prepare(&device);
  if(test=="start_with_antilag"){
   check(LegacyLatency::Running(),"native producer must start beside AntiLag2 without frame IDs");
   check(!LegacyLatency::ProcessTimeline().Blocked(),"native producer poisoned its timeline");
   auto id=LegacyLatency::FrameId();check(id==1,"first native frame ID must be 1");
   check(fg.ids.Bind(1,id),"native ID must bind to first source frame");
   LegacyLatency::PresentStart();LegacyLatency::PresentEnd(true);
   LegacyLatency::Prepare(&device);
   check(LegacyLatency::FrameId()==2,"source Present must advance the shared timeline exactly once");
   check(fg.ids.Bind(2,LegacyLatency::FrameId()),"next source frame must bind a fresh ID");
  } else if(test=="temporary_registration"){
   LegacyLatency::Stop();
   check(!InputCommon::get_avaliable_inputs()[LowLatencyInput::OptiScaler],"stopped producer left a permanent synthetic registration");
   check(Config::Instance()->LowLatencyInput.value_or_default()==LowLatencyInput::Auto,"stop must restore prior input selection");
  } else {
   const auto& modes=InputCommon::currently_active_tech.load()->modes;
   check(!modes.empty()&&modes.front().low_latency_enabled,"native sleep mode did not reach the selected output while running");
  }
 } else if(test=="antilag_after_native"||test=="async_antilag_after_native"){
  check(LegacyLatency::ProcessTimeline().ReserveNative(1)==1,"reserve failed");
  if(test=="antilag_after_native")InputCommon::register_call(anti,&device);
  else {ID3D12CommandQueue queue;InputCommon::set_async_marker(anti,&queue,{0,MarkerType::OUT_OF_BAND_PRESENT_START});}
  check(!LegacyLatency::ProcessTimeline().Blocked(),"ID-less AntiLag2 must not acquire the native timeline");
 } else if(test=="real_owner_after_native"||test=="antilag_ids_after_native"||test=="opti_real_owner"){
  check(LegacyLatency::ProcessTimeline().ReserveNative(1)==1,"reserve failed");
  if(test=="antilag_ids_after_native"){real=anti;real.noFrameId=false;}
  if(test=="opti_real_owner")real.caller=LowLatencyInput::OptiScaler;
  InputCommon::register_call(real,&device);
  check(LegacyLatency::ProcessTimeline().Blocked(),"real frame-ID owner must latch the timeline closed");
 } else if(test=="antilag_ids_before_native"){
  anti.noFrameId=false;InputCommon::register_call(anti,&device);
  LegacyLatency::Prepare(&device);
  check(!LegacyLatency::ProcessTimeline().NativeUsed(),"producer reserved an ID despite a registered real owner");
  check(!LegacyLatency::Running(),"producer started beside AntiLag2 frame IDs");
 } else if(test=="thread_handoff_native"||test=="classic_thread_guard"){
  InputOwnership::native=test=="thread_handoff_native";
  LegacyLatency::Prepare(&device);check(LegacyLatency::Running(),"producer did not start on its recording thread");
  if(!InputOwnership::native)LegacyLatency::PresentStart();
  sourceThread=202;
  check(LegacyLatency::Running()==InputOwnership::native,"thread ownership changed outside the native bridge");
  if(!InputOwnership::native){LegacyLatency::PresentEnd(true);sourceThread=101;
   check(LegacyLatency::FrameId()==1,"foreign classic PresentEnd advanced the source timeline");}
 } else if(test=="classic_owner"){
  InputOwnership::native=false;InputCommon::register_call(anti,&device);
  LegacyLatency::Prepare(&device);check(!LegacyLatency::Running(),"classic path acquired an external input");
 } else throw std::runtime_error("unknown test");
 std::cout<<"PASS "<<test<<"\n";return 0;
 }catch(const std::exception&e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
'''
    code=pre+'\n'+policy+'\n'+'\n'.join(definitions)+'\n'+legacy+'\n'+main
    return compile_run(repo,overlay,output,'latency',code,
        ['start_with_antilag','temporary_registration','sleep_mode','antilag_after_native',
         'async_antilag_after_native','real_owner_after_native','antilag_ids_after_native',
         'opti_real_owner','antilag_ids_before_native','classic_owner',
         'thread_handoff_native','classic_thread_guard'])

def build_observer(repo,overlay,output):
    src=read_source(repo,overlay,'OptiScaler/inputs/ExternalNrFfx.cpp')
    globals=src[src.index('struct Hold {'):src.index('ComPtr<IUnknown> Identity(')]
    # Graphics/COM identity and queue Signal are boundary doubles. All receipt,
    # lease, reset, submission matching and validation bodies are production.
    identity=r'''
std::mutex frameMutex,signalMutex;
std::function<void(IUnknown*)> duringIdentity;
ComPtr<IUnknown> Identity(IUnknown* value){if(duringIdentity)duringIdentity(value);return {value};}
void ResetList(ID3D12GraphicsCommandList*);
'''
    bodies='\n'.join(extract(src,signature) for signature in [
        'void Reject(', 'UINT64 BeforeSubmit(', 'void AfterSubmit(',
        'bool PreparePresent(', 'void ResetList('])
    main=r'''
int main(int argc,char**argv){try{
 using namespace ExternalNrFfx;
 const std::string test=argc>1?argv[1]:"";
 ID3D12GraphicsCommandList list,list2;ID3D12Resource depth,motion,depthCopy,motionCopy;
 ID3D12CommandQueue queue,otherQueue;ID3D12Fence fenceObject;IFGFeature_Dx12 fg;
 struct Cleanup{~Cleanup(){duringIdentity=nullptr;for(auto& h:holds)h={};gameQueue.Reset();queueIdentity.Reset();fence.Reset();}}cleanup;
 gameQueue=&queue;queueIdentity=&queue;fence=&fenceObject;executionReady=true;
 State::Instance().currentFG=&fg;frameFG=&fg;currentSlot=0;captureThread=101;capturedAt=100;frameTagged=true;
 auto& hold=holds[0];hold.list=&list;hold.listIdentity=&list;hold.depth=&depth;hold.motion=&motion;
 hold.depthCopy=&depthCopy;hold.motionCopy=&motionCopy;hold.serial=1;hold.lease.Record();
 check(gate.Begin(1,reinterpret_cast<std::uintptr_t>(&list),101),"record gate failed");gate.Returned(true);
 ID3D12CommandList* lists[]={&list};
 if(test=="batch_after_present"){
  holds[1]=hold;holds[1].list=&list2;holds[1].listIdentity=&list2;holds[1].serial=2;
  check(!PreparePresent(),"unsubmitted receipt was accepted");
  ID3D12CommandList* batch[]={&list,&list2};const auto ticket=BeforeSubmit(&queue,2,batch);
  check(ticket!=0,"one Execute lost multiple retained recordings after Present");
  ResetList(&list);ResetList(&list2);AfterSubmit(&queue,ticket);
  check(holds[0].lease.Confirmed()&&holds[1].lease.Confirmed(),"one submission fence did not confirm every matched recording");
  check(!holds[0].lease.Reusable(0)&&!holds[1].lease.Reusable(0),"batch resources released before ordered fence completion");
  check(holds[0].lease.Reusable(1)&&holds[1].lease.Reusable(1),"completed batch cannot reclaim all retained slots");
 } else if(test=="present_before_submit"){
  sourceThread=202;check(!PreparePresent(),"unsubmitted guides were accepted for Present");
  check(currentSlot==-1,"rejected Present kept presentation ownership");
  const auto serial=BeforeSubmit(&queue,1,lists);
  check(serial!=0,"Present consumption lost lifetime observation of a later Execute");
  ResetList(&list);
  check(depth.refs>1&&depthCopy.refs>1&&!hold.lease.Reusable(UINT64_MAX),"Reset released submitted inputs while Signal was pending");
  AfterSubmit(&queue,serial);
  check(hold.lease.Confirmed()&&!hold.lease.Reusable(0)&&hold.lease.Reusable(1),"orphaned receipt did not retire against the queued fence");
 } else if(test=="reset_unsubmitted"){
  ResetList(&list);check(currentSlot==-1,"unsubmitted reset did not cancel current receipt");
  check(hold.lease.Reusable(0)&&depth.refs==1&&depthCopy.refs==1,"unsubmitted reset retained resources");
 } else {
  const bool wrong=test=="wrong_queue";
  const auto serial=BeforeSubmit(wrong?&otherQueue:&queue,1,lists);
  if(wrong){check(!serial&&unsafeSubmission.Blocked(),"wrong queue was not latched");
   check(depth.refs>1&&depthCopy.refs>1,"wrong queue released GPU resources");
  }else{
   check(serial==1,"first source submission was not observed");
   if(test=="reset_pending_signal"){
    ResetList(&list);check(depth.refs>1&&depthCopy.refs>1,"reset during submission released GPU resources");
    check(BeforeSubmit(&queue,1,lists)==0&&!unsafeSubmission.Blocked(),"new recording reused a pending old submission identity");
   }
   if(test=="failed_signal")queue.signalResult=-1;
   AfterSubmit(&queue,serial);
   if(test=="failed_signal"){
    check(unsafeSubmission.Blocked()&&!hold.lease.Reusable(UINT64_MAX),"failed Signal released or reused resources");
   }else if(test=="duplicate_recording"){
    BeforeSubmit(&queue,1,lists);check(unsafeSubmission.Blocked(),"same recording executed twice without rejection");
   }else if(test=="reset_confirmed"||test=="reset_during_lookup"){
    check(hold.lease.Confirmed(),"source Signal did not confirm receipt");
    if(test=="reset_confirmed")ResetList(&list);
    else {duringIdentity=[&](IUnknown*){duringIdentity=nullptr;ResetList(&list);};}
    check(BeforeSubmit(&queue,1,lists)==0,"fresh recording on reset command-list object matched old capture");
    check(!unsafeSubmission.Blocked(),"ordinary command-list recycling latched unsafe submission");
    check(depth.refs>1&&depthCopy.refs>1&&!hold.lease.Reusable(0),"reset released in-flight inputs before fence completion");
    sourceThread=202;check(PreparePresent(),"confirmed guides lost their cross-thread source Present receipt");
    check(!PreparePresent(),"receipt was presented more than once");
    check(hold.lease.Reusable(1),"completed submission cannot reclaim its ring slot");
   }else if(test=="cross_thread_receipt"){
    sourceThread=202;check(PreparePresent(),"different recording/Present threads rejected valid queued inputs");
   }else if(test!="reset_pending_signal")throw std::runtime_error("unknown test");
  }
 }
 std::cout<<"PASS "<<test<<"\n";return 0;
 }catch(const std::exception&e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
'''
    pre=(Path(__file__).parent/'observer_stubs.h').read_text()
    return compile_run(repo,overlay,output,'observer',pre+'\nnamespace ExternalNrFfx{\n'+globals+identity+bodies+'\n}\n'+main,
        ['present_before_submit','batch_after_present','reset_confirmed','reset_during_lookup','reset_pending_signal','reset_unsubmitted',
         'duplicate_recording','wrong_queue','failed_signal','cross_thread_receipt'])

def compile_run(repo,overlay,out,name,code,cases):
    out.mkdir(parents=True,exist_ok=True)
    cpp=out/(name+'.cpp');cpp.write_text(code)
    binary=out/name
    include=[]
    if overlay:
        include+=['-I'+str(overlay/'OptiScaler/low_latency'),'-I'+str(overlay/'OptiScaler/inputs')]
    include+=['-I'+str(repo/'OptiScaler/low_latency'),'-I'+str(repo/'OptiScaler/inputs')]
    cmd=['g++','-std=c++20','-pthread','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all',*include,str(cpp),'-o',str(binary)]
    build=subprocess.run(cmd,capture_output=True,text=True)
    (out/(name+'-build.log')).write_text(build.stdout+build.stderr)
    if build.returncode:
        print(build.stderr);raise RuntimeError(name+' harness failed to compile')
    results=[]
    for case in cases:
        p=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=5)
        results.append({'case':case,'passed':p.returncode==0,'returncode':p.returncode,'output':p.stdout+p.stderr})
    return {'name':name,'executed_source_sha256':hashlib.sha256(code.encode()).hexdigest(),'cases':results}

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--overlay',type=Path);p.add_argument('--out',required=True,type=Path)
    args=p.parse_args();reports=[build_latency(args.repo,args.overlay,args.out),
                                build_observer(args.repo,args.overlay,args.out)]
    result={'gpu_tested':False,'vendor_executed':False,'reports':reports}
    (args.out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    for report in reports:
        for case in report['cases']:print(case['output'],end='')
    return int(any(not case['passed'] for report in reports for case in report['cases']))

if __name__=='__main__':sys.exit(main())
