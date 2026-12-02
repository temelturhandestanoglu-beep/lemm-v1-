#!/usr/bin/env python3
"""Actual FFX Evaluate tail/reset ingestion; AE, probe and SDK boundaries modeled."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--source-ref');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
path='OptiScaler/upscalers/ffx/FFXFeature_Dx12.cpp';header='OptiScaler/upscalers/ffx/FFXFeature_Dx12.h'
def source(name):
    return subprocess.check_output(['git','show',a.source_ref+':'+name],cwd=root,text=True) if a.source_ref else (root/name).read_text()
s=source(path);h=source(header)
start=s.index('    if (_customAutoExposure)',s.index('const auto restoreResourceStates103'))
end=s.index('\nbool FFXFeatureDx12::InitFFX',start)
body=s[start:end].rstrip().rsplit('}',1)[0]
reset_start=s.index('    unsigned int reset;');reset=s[reset_start:s.index('    GetRenderResolution(',reset_start)]
member='\n'.join(line for line in h.splitlines() if 'bool _aeFallbackGap104' in line)
unit=r'''
#include <array>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
constexpr int FFX_API_RESOURCE_STATE_COMPUTE_READ=1,FFX_API_RETURN_OK=0,FFX_API_RETURN_ERROR_RUNTIME_ERROR=1,NVSDK_NGX_Parameter_Reset=0;
int ffxApiGetResourceDX12(int resource,int){return resource;}
int ffxApiGetResourceDX12(const int* resource,int){return *resource;}
struct Parameters {bool reset=false;int Get(int,unsigned* value){*value=reset?1:0;return 0;}};
struct DispatchParams {int header=0;struct {unsigned width=64,height=32;} renderSize;float preExposure=1,frameTimeDelta=16;bool reset=false;int exposure=0,color=0;};
struct Context {DispatchParams* params=nullptr;int result=FFX_API_RETURN_OK;std::vector<bool> resets;};
namespace FfxApiProxy {int D3D12_Dispatch(Context** context,int* header){auto& c=**context;assert(header==&c.params->header);c.resets.push_back(c.params->reset);return c.result;}}
namespace DlssNr::Backend::LmxxfProbe {struct Evidence {bool sampled=false;int list=0;};Evidence& CurrentEvidence(){static Evidence p;return p;}}
struct State {std::array<bool,1> changeBackend{};static State& Instance(){static State s;return s;}};
struct Helper {bool ae=false,fallback=true;int copied=0;std::vector<bool> resets;
 bool Dispatch(int,int,unsigned,unsigned,float,float,bool reset){resets.push_back(reset);return ae;}
 bool Fallback(int,int,int,unsigned,unsigned){if(fallback)++copied;return fallback;}
 int Exposure(){return 7;}};
struct Int8Color { int* Dispatch(int,int) { return nullptr; } };
struct Harness {Int8Color* _int8Color=nullptr;Helper helper;Helper* _autoExposure=&helper;bool _customAutoExposure=true;int _frameCount=0;
 @MEMBER@
 int InCommandList=1,paramColor=2,paramOutput=3,restores=0;DispatchParams params;Context context;Context* _context=&context;
 Parameters parameters;Parameters* InParameters=&parameters;struct {unsigned Id=0;} handle;auto* Handle(){return &handle;}
 Harness(){context.params=&params;}
 bool Evaluate(bool gameReset=false){parameters.reset=gameReset;params={};@RESET@ auto restoreResourceStates103=[&]{++restores;};@BODY@}
};
static void Resets(const std::vector<bool>& got,std::initializer_list<bool> expected){assert(got==std::vector<bool>(expected));}
@CASES@
'''.replace('@BODY@',body).replace('@RESET@',reset).replace('@MEMBER@',member)
cases=r'''
int main(int argc,char** argv){assert(argc==2);Harness h;const std::string which=argv[1];
 if(which=="fallback-valid"){
  assert(h.Evaluate());assert(h.helper.copied==1&&h.context.resets.empty()&&h.restores==1&&h._frameCount==1);
 }else if(which=="fallback-unavailable"){
  h.helper.fallback=false;assert(!h.Evaluate());assert(h.helper.copied==0&&h.context.resets.empty()&&h.restores==1&&h._frameCount==0);
 }else if(which=="ae-success"){
  h.helper.ae=true;assert(h.Evaluate());assert(h.helper.copied==0&&h.params.exposure==7&&h._frameCount==1);Resets(h.context.resets,{false});Resets(h.helper.resets,{false});
 }else if(which=="uninterrupted"){
  h.helper.ae=true;for(unsigned i=0;i<4;++i)assert(h.Evaluate());Resets(h.context.resets,{false,false,false,false});Resets(h.helper.resets,{false,false,false,false});
 }else if(which=="fallback-gap"){
  h.helper.ae=true;assert(h.Evaluate());h.helper.ae=false;assert(h.Evaluate());assert(h.Evaluate());h.helper.ae=true;assert(h.Evaluate());assert(h.Evaluate());
  Resets(h.context.resets,{false,true,false});Resets(h.helper.resets,{false,false,false,false,false});assert(h.helper.copied==2&&h._frameCount==5);
 }else if(which=="unavailable-gap"){
  h.helper.fallback=false;assert(!h.Evaluate());h.helper.ae=true;assert(h.Evaluate());assert(h.Evaluate());
  Resets(h.context.resets,{true,false});Resets(h.helper.resets,{false,false,false});assert(h._frameCount==2);
 }else if(which=="sdk-failure-gap"){
  assert(h.Evaluate());h.helper.ae=true;h.context.result=2;assert(!h.Evaluate());assert(!h.Evaluate());h.context.result=FFX_API_RETURN_OK;assert(h.Evaluate());assert(h.Evaluate());
  Resets(h.context.resets,{true,true,true,false});Resets(h.helper.resets,{false,false,false,false,false});assert(h._frameCount==3);
 }else if(which=="user-reset"){
  h.helper.ae=true;assert(h.Evaluate(true));assert(h.Evaluate());h.helper.ae=false;assert(h.Evaluate(true));h.helper.ae=true;assert(h.Evaluate());assert(h.Evaluate(true));assert(h.Evaluate());
  Resets(h.context.resets,{true,false,true,true,false});Resets(h.helper.resets,{true,false,true,false,true,false});
 }else if(which=="noncustom"){
  h._customAutoExposure=false;assert(h.Evaluate());assert(h.Evaluate(true));assert(h.helper.resets.empty()&&h.helper.copied==0);Resets(h.context.resets,{false,true});
 }else if(which=="sdk-failure-normal"){
  h.helper.ae=true;h.context.result=2;assert(!h.Evaluate());h.context.result=FFX_API_RETURN_OK;assert(h.Evaluate());Resets(h.context.resets,{false,false});Resets(h.helper.resets,{false,false});
 }else return 2;
 std::puts("PASS: actual FFX caller preserves valid output and resets only skipped SDK history, without resetting AE recurrence");
}
'''
unit=unit.replace('@CASES@',cases)
cpp=a.out/'probe.cpp';cpp.write_text(unit);exe=a.out/'probe'
commands=[('compile',['g++','-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',str(cpp),'-o',str(exe)])]
names=['fallback-valid','fallback-unavailable','ae-success','uninterrupted','fallback-gap','unavailable-gap','sdk-failure-gap','user-reset','noncustom','sdk-failure-normal']
commands += [(n,[str(exe),n]) for n in names]
r=[]
for name,cmd in commands:
 x=subprocess.run(cmd,text=True,capture_output=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'),timeout=30);(a.out/(name+'.log')).write_text(x.stdout+x.stderr);print(name,x.returncode,x.stdout+x.stderr,flush=True)
 code=x.returncode if 'ERROR: AddressSanitizer' not in x.stderr and 'runtime error:' not in x.stderr else 99
 r.append(dict(name=name,command=cmd,exit_code=code))
 if name=='compile' and code:break
passed=len(r)==1+len(names) and all(x['exit_code']==0 for x in r)
(a.out/'results.json').write_text(json.dumps(dict(passed=passed,production_sha256={path:hashlib.sha256(s.encode()).hexdigest(),header:hashlib.sha256(h.encode()).hexdigest()},fixture_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),probe_sha256=hashlib.sha256(unit.encode()).hexdigest(),physical_gpu=False,results=r),indent=2)+'\n')
raise SystemExit(not passed)
