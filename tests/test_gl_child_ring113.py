#!/usr/bin/env python3
"""Execute the complete production GL child Present with controlled GPU completion."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

DRIVER=r'''
int main(int argc,char**argv){
 if(argc!=2)return 2;
 const std::string mode=argv[1];Lemmylevni::Telemetry::SetEnabled(true);
 ID3D12Device device;ID3D12CommandQueue queue;
 ID3D12Resource colours[3],overlays[3],motion,depth;
 Guides g;g.motion=&motion;g.depth=&depth;
 OpenGlPresenter p;CHECK(p.Create(reinterpret_cast<HWND>(1),&device,&queue,1280,720,0));
 Gpu::automatic=false;
 if(mode=="spurious-wake")spuriousWake=true;
 const bool first=p.Present(&overlays[0],&colours[0],g,&queue);
 std::cout<<"first="<<first<<" waits="<<waitGrants.size()<<" max_ms="<<(waitGrants.empty()?0:*std::max_element(waitGrants.begin(),waitGrants.end()))<<std::endl;
 if(mode=="first-two"){
   const bool second=p.Present(&overlays[1],&colours[1],g,&queue);
   std::cout<<"second="<<second<<" waits="<<waitGrants.size()<<std::endl;
   CHECK(first&&second&&waitGrants.empty());
   CHECK(hudlessTags.size()==2&&hudlessTags[0]!=hudlessTags[1]);
   CHECK(resetAllocators.size()==2&&resetAllocators[0]!=resetAllocators[1]);
   CHECK(resetLists.size()==2&&resetLists[0]!=resetLists[1]);
 }else if(mode=="reuse-timeout"){
   CHECK(first);CHECK(p.Present(&overlays[1],&colours[1],g,&queue));
   const auto submits=Gpu::executes;
   CHECK(!p.Present(&overlays[2],&colours[2],g,&queue));
   CHECK(!waitGrants.empty()&&*std::max_element(waitGrants.begin(),waitGrants.end())<=100);
   CHECK(Gpu::executes==submits&&!p.retiring);
   Gpu::completed=Gpu::lastSignal;
   CHECK(p.Present(&overlays[2],&colours[2],g,&queue));
   std::cout<<"reuse_grant_ms="<<waitGrants.back()<<" submissions_during_timeout=0"<<std::endl;
 }else if(mode=="reuse-completion"){
   CHECK(first);CHECK(p.Present(&overlays[1],&colours[1],g,&queue));
   completeOnWait=true;
   CHECK(p.Present(&overlays[2],&colours[2],g,&queue));
   CHECK(waitGrants.size()==1&&waitGrants[0]==100);
   CHECK(resetAllocators.size()==3&&resetAllocators[0]==resetAllocators[2]);
 }else if(mode=="queue-barriers"){
   CHECK(first&&registeredQueue==&queue);
   CHECK(submittedQueues.size()==1&&submittedQueues[0]==registeredQueue);
   const std::vector<int> expected{112,10,121,102,10,120,20,30,41,42,43,50};
   CHECK(operationTrace==expected);
   ID3D12CommandQueue foreign;
   CHECK(!p.Present(&overlays[1],&colours[1],g,&foreign));
   CHECK(operationTrace==expected&&submittedQueues.size()==1);
   std::cout<<"registered_queue_matches=1 barrier_copy_order=1 foreign_queue_rejected=1"<<std::endl;
 }else if(mode=="cpu-read-ownership"){
   CHECK(first);CHECK(!p.CanWrite());
   CHECK(!p.retiring);
   Gpu::completed=Gpu::lastSignal;CHECK(p.CanWrite());
 }else if(mode=="event-lifetime"||mode=="spurious-wake"){
   if(first){CHECK(p.Present(&overlays[1],&colours[1],g,&queue));CHECK(!p.Present(&overlays[2],&colours[2],g,&queue));}
   std::cout<<"arms="<<eventArms<<" closed_pending="<<earlyClose<<" open="<<openEvents<<std::endl;
   CHECK(eventArms==1&&earlyClose==0&&openEvents==1);
   CHECK(first);
   const auto submits=Gpu::executes;
   CHECK(!p.Present(&overlays[2],&colours[2],g,&queue));
   CHECK(eventArms==1&&earlyClose==0&&openEvents==1&&Gpu::executes==submits&&!p.retiring);
   Gpu::completed=Gpu::lastSignal;
   CHECK(p.Present(&overlays[2],&colours[2],g,&queue));
   Gpu::automatic=true;CHECK(p.Release());CHECK(openEvents==0&&earlyClose==0);
 }else if(mode=="native-resume"){
   CHECK(first&&p.visible&&p.enabled);
   CHECK(!p.CanWrite()&&!p.retiring&&!p.visible&&!p.enabled);
   bool failed=false;
   p.Step(reinterpret_cast<HWND>(1),&device,&queue,&overlays[1],&colours[1],g,failed);
   CHECK(!failed&&!p.retiring);
   Gpu::completed=Gpu::lastSignal;
   CHECK(p.CanWrite());
   p.Step(reinterpret_cast<HWND>(1),&device,&queue,&overlays[2],&colours[2],g,failed);
   CHECK(!failed&&!p.retiring&&p.visible&&p.enabled);
 }else if(mode=="removed"){
   CHECK(first);Gpu::removed=true;
   CHECK(!p.Present(&overlays[1],&colours[1],g,&queue));
 }else return 2;
 Gpu::automatic=true;CHECK(p.Release());
 std::cout<<"PASS "<<mode<<std::endl;return 0;
}
'''

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--repo',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    root=args.repo.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(root/'tests'))
    from child_presenter_fixture import render
    paths={'SETTINGS':'OptiScaler/dlssnr/amd/ChildFgSettings.h','GL':'OptiScaler/dlssnr/amd/FgChildPresenter.h','VK':'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp','XELL':'OptiScaler/low_latency/input/input_xell.cpp'}
    sources={k:(root/v).read_text() for k,v in paths.items()}
    unit=render(root,sources).split('int main(){')[0]
    needle='HANDLE CreateEventW(void*,BOOL,BOOL,void*){return Gpu::failEvent?nullptr:reinterpret_cast<void*>(1);}int WaitForSingleObject(HANDLE,int){return Gpu::failWait?258:WAIT_OBJECT_0;}void CloseHandle(HANDLE){}'
    if needle not in unit:raise RuntimeError('fixture Win32 wait boundary changed')
    unit=unit.replace(needle,r'''std::vector<unsigned> waitGrants;
HANDLE CreateEventW(void*,BOOL,BOOL,void*){if(Gpu::failEvent)return nullptr;CHECK(nextEvent<64);auto&e=events[nextEvent++];e.open=true;++openEvents;return &e;}
int WaitForSingleObject(HANDLE h,int ms){CHECK(h&&static_cast<Event*>(h)->open);waitGrants.push_back(ms);if(completeOnWait){Gpu::completed=Gpu::lastSignal;return WAIT_OBJECT_0;}return spuriousWake?WAIT_OBJECT_0:258;}
void CloseHandle(HANDLE h){auto&e=*static_cast<Event*>(h);CHECK(e.open);if(!Gpu::removed&&e.target>Gpu::completed)++earlyClose;e.open=false;--openEvents;}''')
    if 'BOOL ResetEvent(' not in unit:
        unit=unit.replace('std::vector<unsigned> waitGrants;','std::vector<unsigned> waitGrants;\nBOOL ResetEvent(HANDLE h){CHECK(h&&static_cast<Event*>(h)->open);return TRUE;}')
    if 'WAIT_TIMEOUT=258' not in unit:
        unit=unit.replace('std::vector<unsigned> waitGrants;','constexpr int WAIT_TIMEOUT=258;\nstd::vector<unsigned> waitGrants;')
    # Each native Create call produces a distinct identity; singleton doubles would
    # let a nominal two-slot ring accidentally reuse the same texture/allocator.
    replacements={
        'static ID3D12Resource v;p->ptr=&v;return fault==Fault::Resource?-1:0;':
          'static ID3D12Resource values[32];static unsigned next=0;CHECK(next<32);p->ptr=&values[next++];return fault==Fault::Resource?-1:0;',
        'static ID3D12CommandAllocator v;p->ptr=&v;return 0;':
          'static ID3D12CommandAllocator values[32];static unsigned next=0;CHECK(next<32);p->ptr=&values[next++];return 0;',
        'static ID3D12GraphicsCommandList v;p->ptr=&v;return 0;':
          'static ID3D12GraphicsCommandList values[32];static unsigned next=0;CHECK(next<32);p->ptr=&values[next++];return 0;',
        'struct ID3D12CommandList {};':
          'struct Event{bool open=false;uint64_t target=0;}; Event events[64];unsigned nextEvent=0,eventArms=0,earlyClose=0,openEvents=0;bool spuriousWake=false,completeOnWait=false; void* registeredQueue=nullptr; std::vector<void*> submittedQueues; std::vector<int> operationTrace; std::vector<void*> resetAllocators,resetLists; std::vector<ID3D12Resource*> hudlessTags; struct ID3D12CommandList {};',
        'int SetEventOnCompletion(uint64_t,HANDLE){return Gpu::failArm?-1:0;}':
          'int SetEventOnCompletion(uint64_t value,HANDLE h){if(Gpu::failArm)return -1;CHECK(h&&static_cast<Event*>(h)->open);static_cast<Event*>(h)->target=value;++eventArms;return 0;}',
        'int Reset(ID3D12CommandAllocator*,void*){return fault==Fault::CommandReset?-1:0;}':
          'int Reset(ID3D12CommandAllocator* allocator,void*){resetAllocators.push_back(allocator);resetLists.push_back(this);return fault==Fault::CommandReset?-1:0;}',
        'int Tag(void*,void*,unsigned,xefg_swapchain_d3d12_resource_data_t*p){':
          'int Tag(void*,void*,unsigned,xefg_swapchain_d3d12_resource_data_t*p){operationTrace.push_back(40+p->type);if(p->type==XEFG_SWAPCHAIN_RES_HUDLESS_COLOR)hudlessTags.push_back(p->pResource);',
        'int Initialize(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,void*,ID3D12CommandQueue*,IDXGIFactory2*,xefg_swapchain_d3d12_init_params_t*){':
          'int Initialize(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,void*,ID3D12CommandQueue* q,IDXGIFactory2*,xefg_swapchain_d3d12_init_params_t*){registeredQueue=q;',
        'void ExecuteCommandLists(int,ID3D12CommandList**){++Gpu::executes;}':
          'void ExecuteCommandLists(int,ID3D12CommandList**){++Gpu::executes;submittedQueues.push_back(this);operationTrace.push_back(20);}',
        'int Signal(ID3D12Fence*,uint64_t value){++Gpu::signals;':
          'int Signal(ID3D12Fence*,uint64_t value){++Gpu::signals;operationTrace.push_back(30);',
        'void CopyResource(ID3D12Resource*,ID3D12Resource*){}':
          'void CopyResource(ID3D12Resource*,ID3D12Resource*){operationTrace.push_back(10);}',
        'void Transition(ID3D12GraphicsCommandList*,ID3D12Resource*,int,int){}':
          'void Transition(ID3D12GraphicsCommandList*,ID3D12Resource*,int before,int after){operationTrace.push_back(100+10*before+after);}',
        'int Present(int,int){++Gpu::presents;':
          'int Present(int,int){++Gpu::presents;operationTrace.push_back(50);',
    }
    for before,after in replacements.items():
        if unit.count(before)!=1:raise RuntimeError('D3D boundary changed: '+before)
        unit=unit.replace(before,after)
    cpp=out/'child-ring.cpp';cpp.write_text(unit+DRIVER);exe=out/'child-ring' 
    command=['c++','-include',str(root/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)]
    compile=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compile.stdout+compile.stderr)
    rows=[]
    if not compile.returncode:
        for case in ['first-two','reuse-timeout','reuse-completion','queue-barriers','cpu-read-ownership','removed','event-lifetime','spurious-wake','native-resume']:
            run=subprocess.run([str(exe),case],capture_output=True,text=True,timeout=15);output=run.stdout+run.stderr
            rows.append({'case':case,'exit_code':run.returncode,'output':output});(out/(case+'.log')).write_text(output);print(case,run.returncode,output.strip())
    else:print(compile.stderr)
    passed=not compile.returncode and len(rows)==9 and all(not row['exit_code'] for row in rows)
    (out/'results.json').write_text(json.dumps({'passed':passed,'command':command,'compile_exit_code':compile.returncode,'cases':rows,'source_sha256':{paths[k]:hashlib.sha256(t.encode()).hexdigest() for k,t in sources.items()},'windows_executed':False,'gpu_executed':False},indent=2)+'\n')
    return int(not passed)
if __name__=='__main__':raise SystemExit(main())
