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
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#define NR_EMBEDDED_OWNER 1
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
 ID3D12Device*device=nullptr;D3D12_RESOURCE_DESC desc{};unsigned refs=1;bool writable=true;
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
struct ID3D12GraphicsCommandList{void CopyResource(ID3D12Resource*to,ID3D12Resource*from){assert(to&&from);}};
struct XefgResource{
 uint32_t type=0,validity=0;ID3D12Resource*resource=nullptr;
 uint32_t base[2]{},size[2]{16,16};D3D12_RESOURCE_STATES state=0;
};
int t_own=0,t_dlssg_handed=0,t_in_present=0;
template<class...Args>void log(const char*,Args...){}
void transition(ID3D12GraphicsCommandList*,ID3D12Resource*,int,int){}
namespace nr::embedded{
bool admit(){return true;}
bool writable_resource(ID3D12Resource*r){return r->writable;}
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
std::map<uint32_t,uint32_t> sdkReset;
int32_t sdkConstants(void*,uint32_t id,const void*bytes){
 uint32_t value=77;std::memcpy(&value,static_cast<const uint8_t*>(bytes)+xd::kResetAt,4);
 assert(!sdkReset.contains(id));sdkReset[id]=value;return 0;
}
struct Replay{
 int context=0;ID3D12Device device;ID3D12Resource depth,motion;ID3D12GraphicsCommandList list;
 Replay(){depth.device=motion.device=&device;}
 void constants(uint32_t id,uint32_t reset=0){
  uint8_t bytes[xd::kConstants]{};std::memcpy(bytes+xd::kResetAt,&reset,4);
  const auto result=xefg_constants(sdkConstants,nullptr,&context,id,bytes);assert(result==0);
 }
 bool tag(uint32_t id,unsigned type,bool fail=false){
  XefgResource input;input.type=type;input.resource=type==1?&depth:&motion;XefgResource use=input;
  device.failAllocation=fail;xd::tag(&context,&list,id,input,&use);device.failAllocation=false;
  return use.resource==input.resource;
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
 Replay r;xd::on=true;bool good=true;
 if(mode=="cold"){
  fgd::selected_lag=lag;r.frame(100,early);good=sdkReset[100]==1;
 }else if(mode=="isolation"){
  r.warm(100-lag);fgd::selected_lag=lag;
  // Future-frame tags fall back before the current frame's constants.
  r.tag(101,1);r.tag(101,2);
  r.frame(100,early);r.constants(101);
  good=sdkReset[100]==0&&sdkReset[101]==1;
 }else{
  r.warm(100-lag,mode=="missing-depth"?"depth":mode=="missing-motion"?"motion":"",mode=="game-reset"?1:0);
  if(lag==2)r.warm(99);
  fgd::selected_lag=lag;r.frame(100,early,mode=="allocate-current-fails");
  const unsigned expected=(mode=="missing-depth"||mode=="missing-motion"||mode=="game-reset")?1:0;
  good=sdkReset[100]==expected;
  if(mode=="missing-depth"||mode=="missing-motion"){
   // Once complete input history exists, reset must not continue every frame.
   if(lag==2)r.frame(101,early);
   r.frame(100+lag,early);good=good&&sdkReset[100+lag]==0;
  }
  if(mode=="allocate-current-fails"){
   // Current allocation failure leaves the delayed source intact now; it is
   // the corresponding later source that lacks a retained depth image.
   if(lag==2)r.frame(101,early);
   r.frame(100+lag,early);good=good&&sdkReset[100+lag]==1;
  }
 }
 std::cout<<"case="<<mode<<" order="<<argv[2]<<" lag="<<lag;
 for(const auto&[id,reset]:sdkReset)std::cout<<" frame"<<id<<"="<<reset;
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
    unit=PREFIX+ring+'\nusing PFN_XefgConstants=int32_t(*)(void*,uint32_t,const void*);\n'+constants+MAIN
    cpp,exe=out/'actual.cpp',out/'actual'
    cpp.write_text(unit)
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
             '-fno-sanitize-recover=all','-pthread',str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases=[]
    if not build.returncode:
        for scenario in ('cold','warm','missing-depth','missing-motion','allocate-current-fails','isolation','game-reset'):
            for order in ('resources-first','constants-first'):
                for lag in (1,2):
                    run=subprocess.run([str(exe),scenario,order,str(lag)],capture_output=True,text=True,timeout=5)
                    name=f'{scenario}-{order}-{lag}'
                    (out/(name+'.log')).write_text(run.stdout+run.stderr)
                    cases.append(dict(case=name,exit_code=run.returncode,output=run.stdout+run.stderr))
                    print(name,run.returncode,run.stdout.strip(),flush=True)
    else:
        print(build.stdout+build.stderr)
    report=dict(passed=not build.returncode and len(cases)==28 and all(row['exit_code']==0 for row in cases),
        source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        extracted_sha256={name:hashlib.sha256(value.encode()).hexdigest() for name,value in [('xd_namespace',ring),('xefg_constants',constants)]},
        compile_command=command,compile_exit=build.returncode,cases=cases,
        windows_executed=False,physical_gpu_executed=False,vendor_executed=False,
        scope='Actual complete native xd ring/tag/copy logic and xefg_constants; controlled COM/allocation/command-copy and SDK callback boundaries.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())
