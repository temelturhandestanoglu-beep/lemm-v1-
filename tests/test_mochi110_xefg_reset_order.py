#!/usr/bin/env python3
"""Run the actual native XeFG ring/tag/constants code across input call orders.

This catches a reset attached to the next/wrong frame when constants arrive
before a missing delayed guide. Allocation/COM/command-copy/SDK boundaries are
CPU doubles; no vendor DLL, Windows, physical GPU, or rendered pixels execute.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def method(source, marker):
    start = source.index(marker)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


PREFIX = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <utility>
#include <memory>
#include <mutex>
#include <string>
#include <set>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#define NR_EMBEDDED_OWNER 1
#include "OptiScaler/dlssnr/backend/MochizukiNativeDeferred.h"
#define IID_PPV_ARGS(p) nullptr,reinterpret_cast<void**>(p)
using HRESULT=int;using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2;
constexpr int D3D12_HEAP_TYPE_DEFAULT=0,D3D12_HEAP_FLAG_NONE=0;
inline bool FAILED(HRESULT hr){return hr<0;}
struct D3D12_HEAP_PROPERTIES{int Type=0;};
struct D3D12_RESOURCE_DESC{
 int Dimension=2;uint64_t Width=16;unsigned Height=16,DepthOrArraySize=1,MipLevels=1;int Format=1;
 struct{unsigned Count=1,Quality=0;}SampleDesc;
 int Layout=0,Flags=0;
};
struct ID3D12Device;
struct ID3D12Resource{
 ID3D12Device*device=nullptr;D3D12_RESOURCE_DESC desc{};unsigned refs=1;bool writable=true;uint32_t content=0;
 auto GetDesc()const{return desc;}
 HRESULT GetDevice(void*,void**out){*out=device;return device?0:-1;}
 void AddRef(){++refs;}void Release(){assert(refs);--refs;}
};
struct ID3D12Device{
 bool failAllocation=false;std::vector<std::unique_ptr<ID3D12Resource>>owned;
 HRESULT CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC*d,int,void*,void*,void**out){
  if(failAllocation){*out=nullptr;return -1;}
  auto p=std::make_unique<ID3D12Resource>();p->device=this;p->desc=*d;*out=p.get();owned.push_back(std::move(p));return 0;
 }
 void Release(){}
};
struct ID3D12GraphicsCommandList{void CopyResource(ID3D12Resource*to,ID3D12Resource*from){assert(to&&from);to->content=from->content;}};
struct XefgResource{
 uint32_t type=0,validity=0;ID3D12Resource*resource=nullptr;
 uint32_t base[2]{},size[2]{16,16};D3D12_RESOURCE_STATES state=0;
};
int t_own=0,t_dlssg_handed=0,t_in_present=0;
template<class...Args>void log(const char*,Args...){}
void transition(ID3D12GraphicsCommandList*,ID3D12Resource*,int,int){}
namespace mochi::native { enum class Reason { ProviderLifetime }; }
nr::gpu::Ticket providerList=std::make_shared<nr::gpu::Recording>();
nr::gpu::Ticket d3d12_recording(ID3D12GraphicsCommandList*){return providerList;}
namespace nr::embedded{
struct Owner {
 struct Snapshot{uint64_t epoch;};
 Snapshot snapshot() const {return {1};}
 void quarantine(mochi::native::Reason){}
};
Owner& owner(){static Owner value;return value;}
std::vector<std::pair<ID3D12Resource*,nr::gpu::Ticket>> held;
void hold_resource(ID3D12Resource*r,const nr::gpu::Ticket&t){held.emplace_back(r,t);}
void observe(const nr::gpu::Ticket&){}
bool admit(){return true;}
bool writable_resource(ID3D12Resource*r){return r->writable&&std::none_of(held.begin(),held.end(),[&](const auto& entry){
 return entry.first==r && !entry.second->strict_ready();});}
}
namespace embedded_copy{void use(ID3D12GraphicsCommandList*,ID3D12Resource*,ID3D12Resource* = nullptr){}}
namespace fgd{
std::atomic<uint64_t>xefg_at{0};unsigned selected_lag=0;
bool driver(void*,void*){return true;}uint64_t frame_now(){return 100;}
uint32_t input_lag(){return selected_lag;}
void unfollowed(const char*){}
}
'''

MAIN = r'''
using TagValues=std::vector<std::pair<uint32_t,uint32_t>>;
TagValues providerReads;
int32_t sdkTag(void*,ID3D12GraphicsCommandList*,uint32_t id,const XefgResource* tag){
 assert(tag->validity==1);providerReads.emplace_back(id,tag->resource->content);return 0;
}
using Calls=std::vector<std::pair<uint32_t,uint32_t>>;
Calls sdkReset;
std::function<int32_t(uint32_t)> constantsResult=[](uint32_t){return 0;};
int32_t sdkConstants(void*,uint32_t id,const void*bytes){
 uint32_t value=77;std::memcpy(&value,static_cast<const uint8_t*>(bytes)+xd::kResetAt,4);
 sdkReset.emplace_back(id,value);return constantsResult(id);
}
struct Replay{
 int context=0;ID3D12Device device;ID3D12Resource depth,motion;ID3D12GraphicsCommandList list;
 Replay(){depth.device=motion.device=&device;xefg_proxy_observed(&context,true);}
 void select(uint32_t id,int result=0){selectResult=result;assert(xefg_present_id<0>(&context,id)==result);}
 void present(){if(xefg_any_pending())xefg_pending(&context);}
 void constants(uint32_t id,uint32_t reset=0,int expectedResult=0){
  uint8_t bytes[xd::kConstants]{};std::memcpy(bytes+xd::kResetAt,&reset,4);
  const auto result=xefg_constants_at<0>(&context,id,bytes);assert(result==expectedResult);
 }
 struct Delivered {bool original;uint32_t content;XefgResource use;};
 Delivered tag(uint32_t id,unsigned type,bool fail=false){
  XefgResource input;input.type=type;input.resource=type==1?&depth:&motion;XefgResource use=input;
  input.resource->content=id;
  device.failAllocation=fail;xd::tag(&context,&list,id,input,&use);device.failAllocation=false;
  return {use.resource==input.resource,use.resource->content,use};
 }
 void warm(uint32_t id,const std::string&missing="",uint32_t reset=0){
  fgd::selected_lag=0;tag(id,1,missing=="depth");tag(id,2,missing=="motion");constants(id,reset);
 }
 void frame(uint32_t id,bool constantsFirst,bool failDepth=false){
  if(constantsFirst)constants(id);
  tag(id,1,failDepth);tag(id,2);
  if(!constantsFirst)constants(id);
 }
};
int main(int argc,char**argv){
 if(argc!=4)return 2;
 const std::string mode=argv[1];const bool early=std::string(argv[2])=="constants-first";
 const unsigned lag=unsigned(std::stoul(argv[3]));
 Replay r;xd::on=true;bool good=true;Calls expected;
 if(mode=="cold"){
  fgd::selected_lag=lag;r.frame(100,early);expected={{100,1}};
 }else if(mode=="isolation"){
  r.warm(100-lag);fgd::selected_lag=lag;
  // Future-frame tags fall back before the current frame's constants.
  r.tag(101,1);r.tag(101,2);
  r.frame(100,early);r.constants(101);
  expected={{100-lag,0},{100,0},{101,1}};
 }else if(mode=="sdk-failure"||mode=="retry-succeeds"||mode=="both-fail"){
  r.warm(98);fgd::selected_lag=2;bool nested=false;
  constantsResult=[&](uint32_t id){
   if(id!=100)return 0;
   if(nested)return mode=="retry-succeeds"?0:-4;
   nested=true;r.tag(102,1);r.tag(102,2); // while the real constants call is running
   if(mode!="sdk-failure")r.constants(100,0,mode=="retry-succeeds"?0:-4);
   return -4;
  };
  r.constants(100,0,-4);
  expected={{98,0},{100,0}};if(mode!="sdk-failure")expected.emplace_back(100,0);
  const bool retained=xefg_any_pending();
  if(mode=="retry-succeeds"){
   r.tag(106,1);r.tag(106,2);const auto d=r.tag(100,1),m=r.tag(100,2);
   good=retained&&!d.original&&!m.original&&d.content==98&&m.content==98;
  }else{
   r.warm(102);fgd::selected_lag=2;const auto d=r.tag(104,1),m=r.tag(104,2);
   good=!retained&&!d.original&&!m.original&&d.content==102&&m.content==102;
   // The callback already recorded a fallback for 102. Its later lag-zero
   // constants must acknowledge that reset before the record can be consumed.
   expected.emplace_back(102,1);
  }
 }else if(mode=="handoff"){
  xefg_deferred_supported.insert(sdkTag);r.warm(98);fgd::selected_lag=2;r.constants(100);
  auto d=r.tag(100,1),m=r.tag(100,2);
  // A writer gets its turn after selection unlocks and before the SDK tag is accepted.
  r.tag(102,1);r.tag(102,2);
  bool queued=defer_xefg_tag(sdkTag,&r.context,100,d.use)&&defer_xefg_tag(sdkTag,&r.context,100,m.use);
  r.select(100);r.present(); // the CPU reservation retires; the accepted tickets still own both images.
  r.tag(106,1);r.tag(106,2);
  bool flushed=xefg_flush_deferred(&r.context,&r.list);
  good=!d.original&&!m.original&&queued&&flushed&&providerReads==TagValues{{100,98},{100,98}};
  expected={{98,0},{100,0}};
  for(const auto& [id,value]:providerReads)std::cout<<"read"<<id<<"="<<value<<" ";
 }else if(mode=="lag-transition"){
  r.warm(98);r.warm(99);fgd::selected_lag=2;r.constants(100);
  fgd::selected_lag=1;const auto d=r.tag(100,1),m=r.tag(100,2);
  expected={{98,0},{99,0},{100,0}};good=!d.original&&!m.original&&d.content==98&&m.content==98;
  std::cout<<"depth="<<d.content<<" motion="<<m.content<<" ";
 }else if(mode=="cancel-missing"){
  fgd::selected_lag=0;r.tag(98,2);r.constants(98);
  XefgResource depth;depth.type=1;depth.resource=&r.depth;auto use=depth;
  xd::tag(&r.context,nullptr,98,depth,&use);
  embedded_cancel_unrecorded_copies();fgd::selected_lag=2;r.constants(100);
  const auto d=r.tag(100,1);expected={{98,0},{100,1}};good=d.original&&r.depth.refs==1;
 }else if(mode=="stale-copy"||mode=="stale-retag"){
  ID3D12Resource stale;stale.device=&r.device;stale.content=94;
  XefgResource input;input.type=1;input.resource=&stale;auto use=input;
  xd::tag(&r.context,nullptr,mode=="stale-copy"?94:98,input,&use);
  r.warm(98);fgd::selected_lag=2;r.constants(100);
  xd::flush(xd::ctxs.at(&r.context),&r.list,false);
  const auto depth=r.tag(100,1);
  good=!depth.original&&depth.content==98&&stale.refs==1;expected={{98,0},{100,0}};
  std::cout<<"depth="<<depth.content<<" sourceRefs="<<stale.refs<<" ";
 }else if(mode=="other-selection"||mode=="other-context"||mode=="failed-selection"||mode=="shared-source"){
  Replay other;const uint32_t source=100-lag;
  r.warm(source);expected.emplace_back(source,0);
  if(mode=="shared-source"){
   fgd::selected_lag=1;r.constants(99);expected.emplace_back(99,0);
  }
  fgd::selected_lag=lag;r.constants(100);expected.emplace_back(100,0);
  r.select(mode=="shared-source"?99:104);
  if(mode=="other-context"){r.select(100);other.select(100);other.present();}
  else {if(mode=="failed-selection")r.select(100,-4);r.present();}
  r.tag(source+4,1);r.tag(source+4,2);
  const auto d=r.tag(100,1),m=r.tag(100,2);
  good=!d.original&&!m.original&&d.content==source&&m.content==source;
 }else if(mode=="present-release"||mode=="cancel-release"||mode=="forget-release"){
  const uint32_t source=100-lag;
  r.select(100);r.warm(source);fgd::selected_lag=lag;r.constants(100);
  const bool wakes=xefg_any_pending(); // Must reach the Present callback even without a queued SDK copy.
  if(mode=="present-release")r.present();
  if(mode=="cancel-release")embedded_cancel_unrecorded_copies();
  if(mode=="forget-release"){xefg_delay_forget(&r.context);xefg_proxy_observed(&r.context,true);}
  const bool cleared=!xefg_any_pending();
  r.warm(source+4);fgd::selected_lag=lag;
  const auto d=r.tag(104,1),m=r.tag(104,2);r.constants(104);
  expected={{source,0},{100,0},{source+4,0},{104,0}};
  good=wakes&&cleared&&!d.original&&!m.original&&d.content==source+4&&m.content==source+4;
  std::cout<<"wake="<<wakes<<" cleared="<<cleared<<" ";
 }else if(mode=="skipped-source"){
  r.warm(98);fgd::selected_lag=2;r.constants(100);
  r.tag(102,1);r.tag(102,2);
  const auto d=r.tag(100,1),m=r.tag(100,2);
  r.select(100);r.present();r.constants(102);r.frame(104,true);
  good=!d.original&&!m.original&&d.content==98&&m.content==98;
  expected={{98,0},{100,0},{102,1},{104,1}};
 }else if(mode=="wrap"||mode=="source-collision"){
  const uint32_t target=mode=="wrap"?0u:100u;
  const uint32_t source=target-lag;
  r.warm(source);fgd::selected_lag=lag;
  if(early)r.constants(target);
  if(mode=="source-collision"){
   // A future frame needs the same rings as the guides already promised for target.
   r.tag(source+4,1);r.tag(source+4,2);
  }
  const auto depth=r.tag(target,1),motion=r.tag(target,2);
  if(!early)r.constants(target);
  good=!depth.original&&depth.content==source&&!motion.original&&motion.content==source;
  expected={{source,0},{target,0}};
  std::cout<<"depth="<<depth.content<<" original="<<depth.original
           <<" motion="<<motion.content<<" original="<<motion.original<<" ";
 }else{
  const uint32_t warmReset=mode=="game-reset"?1:0;
  r.warm(100-lag,mode=="missing-depth"?"depth":mode=="missing-motion"?"motion":"",warmReset);
  expected.emplace_back(100-lag,warmReset);
  if(lag==2){r.warm(99);expected.emplace_back(99,0);}
  fgd::selected_lag=lag;r.frame(100,early,mode=="allocate-current-fails");
  const unsigned reset=(mode=="missing-depth"||mode=="missing-motion"||mode=="game-reset")?1:0;
  expected.emplace_back(100,reset);
  if(mode=="missing-depth"||mode=="missing-motion"||mode=="allocate-current-fails"){
   if(lag==2){r.frame(101,early);expected.emplace_back(101,0);}
   r.frame(100+lag,early);expected.emplace_back(100+lag,mode=="allocate-current-fails"?1:0);
  }
 }
 good=good&&sdkReset==expected;
 std::cout<<"case="<<mode<<" order="<<argv[2]<<" lag="<<lag;
 for(const auto&[id,reset]:sdkReset)std::cout<<" frame"<<id<<"="<<reset;
 if(!good){std::cout<<" expected";for(const auto&[id,reset]:expected)std::cout<<" frame"<<id<<"="<<reset;}
 std::cout<<" passed="<<good<<" windows=false gpu=false vendor=false\n";
 return good?0:1;
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    repo,out=args.repo.resolve(),args.out.resolve()
    if out.is_relative_to(repo):
        parser.error('Evidence must be outside the source tree')
    out.mkdir(parents=True,exist_ok=True)
    path=repo/'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp'
    source=path.read_text()
    start=source.index('namespace xd {')
    ring=source[start:source.index('}  // namespace xd',start)+len('}  // namespace xd')]
    constants=method(source,'int32_t xefg_constants(PFN_XefgConstants real,')
    boundaries='\n'.join(method(source,marker) for marker in (
        'template<int I> int32_t xefg_present_id(', 'void xefg_proxy_observed(',
        'bool xefg_any_pending()', 'bool xefg_pending(', 'void embedded_cancel_unrecorded_copies()',
        'void xefg_delay_forget(', 'bool defer_xefg_tag(', 'bool xefg_flush_deferred('))
    wrapper=method(source,'template <int I> int32_t xefg_constants_at(')
    stubs=r'''
using PFN_XefgTag=int32_t(*)(void*,ID3D12GraphicsCommandList*,uint32_t,const XefgResource*);
struct DeferredXessTag {PFN_XefgTag real;void* context;XefgResource resource;};
mochi::native::DeferredProvider<DeferredXessTag> xefg_deferred;
std::set<PFN_XefgTag> xefg_deferred_supported;
std::mutex xefg_deferred_meta;
int32_t sdkConstants(void*,uint32_t,const void*);
using PFN_XefgConstants=int32_t(*)(void*,uint32_t,const void*);
PFN_XefgConstants real_xefg_constants[]={sdkConstants};
std::atomic<bool> xefg_tracks_present[1]{true};
int selectResult=0;
int32_t selectSDK(void*,uint32_t){return selectResult;}
using PFN_XefgPresentId=int32_t(*)(void*,uint32_t);
PFN_XefgPresentId real_xefg_present_id[]={selectSDK};
namespace fd { std::mutex m;std::unordered_map<void*,int> ctxs;void flush(int&,void*){} }
'''
    unit=PREFIX+ring+stubs+boundaries+'\n'+constants+'\n'+wrapper+MAIN
    cpp,exe=out/'actual.cpp',out/'actual'
    cpp.write_text(unit)
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
             '-fno-sanitize-recover=all','-pthread','-I',str(repo),
             '-I',str(repo/'third_party/mochizuki/windows/src/core'),str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases=[]
    if not build.returncode:
        scenarios=[(scenario,order,lag)
                   for scenario in ('cold','warm','missing-depth','missing-motion','allocate-current-fails','isolation','game-reset','wrap')
                   for order in ('resources-first','constants-first') for lag in (1,2)]
        for scenario in ('source-collision','other-selection','other-context','failed-selection','present-release','cancel-release','forget-release'):
            scenarios.extend((scenario,'constants-first',lag) for lag in (1,2))
        scenarios.extend((scenario,'constants-first',2) for scenario in ('stale-copy','stale-retag','shared-source','skipped-source','handoff','cancel-missing','lag-transition','sdk-failure','both-fail','retry-succeeds'))
        for scenario,order,lag in scenarios:
            run=subprocess.run([str(exe),scenario,order,str(lag)],capture_output=True,text=True,timeout=5)
            name=f'{scenario}-{order}-{lag}'
            (out/(name+'.log')).write_text(run.stdout+run.stderr)
            cases.append(dict(case=name,exit_code=run.returncode,output=run.stdout+run.stderr))
            print(name,run.returncode,run.stdout.strip(),flush=True)
    else:
        print(build.stdout+build.stderr)
    report=dict(passed=not build.returncode and len(cases)==56 and all(row['exit_code']==0 for row in cases),
        source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
        test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        deferred_header_sha256=hashlib.sha256((repo/'OptiScaler/dlssnr/backend/MochizukiNativeDeferred.h').read_bytes()).hexdigest(),
        compiled_unit_sha256=hashlib.sha256(cpp.read_bytes()).hexdigest(),
        extracted_sha256={name:hashlib.sha256(value.encode()).hexdigest() for name,value in [('xd_namespace',ring),('xefg_constants',constants),('lifecycle',boundaries),('constants_wrapper',wrapper)]},
        compile_command=command,compile_exit=build.returncode,cases=cases,
        windows_executed=False,physical_gpu_executed=False,vendor_executed=False,
        scope='Actual native xd ring, delayed copies, constants detour, SetPresentId, deferred provider selection, queue/flush, Present-entry query, cancellation and teardown. Deterministic CPU doubles for COM, D3D recording, resource ownership and vendor callbacks.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())
