#!/usr/bin/env python3
"""Run all four complete production D3D12 Init exports with counted SDK boundaries."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path

def function(src,name):
    start=src.index('NVSDK_NGX_API NVSDK_NGX_Result '+name+'(');end=src.index('{',start)+1;depth=1
    while depth:depth+=(src[end]=='{')-(src[end]=='}');end+=1
    return src[start:end]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    src=(root/'OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp').read_text()
    names=['NVSDK_NGX_D3D12_Init_Ext','NVSDK_NGX_D3D12_Init','NVSDK_NGX_D3D12_Init_ProjectID','NVSDK_NGX_D3D12_Init_with_ProjectID']
    production='\n'.join(function(src,name) for name in names)
    fixture=r'''
#include <cstring>
#include <iostream>
#include <string>
#define NVSDK_NGX_API
#define LOG_FUNC(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
using NVSDK_NGX_Result=int;using NVSDK_NGX_Version=int;using NVSDK_NGX_EngineType=int;
constexpr int NVSDK_NGX_Result_Success=1;
struct ID3D12Device{};struct NVSDK_NGX_FeatureCommonInfo{int LoggingInfo=0;void* InternalData=nullptr;};
enum class FGNvngxReplacement{None,Custom,Daniel};
struct State{
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;
 bool nvngxDx12Inited=false;unsigned long long NVNGX_ApplicationId=0;std::wstring NVNGX_ApplicationDataPath;
 int NVNGX_Version=0,NVNGX_Logger=0,NVNGX_Engine=0;NVSDK_NGX_FeatureCommonInfo*NVNGX_FeatureInfo=nullptr;
 std::string NVNGX_ProjectId,NVNGX_EngineVersion;
 ID3D12Device* currentD3D12Device=nullptr;static State& Instance(){static State s;return s;}
};
struct Flag{bool value=false;bool value_or_default(){return value;}};
struct Config{Flag DLSSEnabled,UseGenericAppIdWithDlss;static Config* Instance(){static Config c;return &c;}};
bool _skipInit=false;constexpr unsigned long long app_id_override=100;constexpr const char* project_id_override="override";
ID3D12Device*D3D12Device=nullptr;int calls=0,generalInit=0,nativeCalls=0;ID3D12Device*expected=nullptr;
unsigned long long expectedApp=42;int expectedLogger=7;bool hostReady=false,providerReady=false,argumentError=false;
void*expectedOpaque=nullptr;
void UpdateInitPaths(NVSDK_NGX_FeatureCommonInfo*){}
struct ScopedInitDx12{bool old=_skipInit;ScopedInitDx12(){_skipInit=true;}~ScopedInitDx12(){_skipInit=old;}};
namespace NVNGXProxy{
void*NVNGXModule(){return reinterpret_cast<void*>(1);}void InitNVNGX(){}void SetDx12Inited(bool){}
int Ext(unsigned long long,const wchar_t*,ID3D12Device*,int,const NVSDK_NGX_FeatureCommonInfo*){++nativeCalls;return 1;}
int Init(unsigned long long,const wchar_t*,ID3D12Device*,const NVSDK_NGX_FeatureCommonInfo*,int){++nativeCalls;return 1;}
int Project(const char*,int,const char*,const wchar_t*,ID3D12Device*,int,const NVSDK_NGX_FeatureCommonInfo*){++nativeCalls;return 1;}
auto D3D12_Init_Ext(){return &Ext;}auto D3D12_Init(){return &Init;}auto D3D12_Init_ProjectID(){return &Project;}
}
namespace Nvngx_FG{
int D3D12_Init_Ext(unsigned long long app,const wchar_t* path,ID3D12Device*device,int version,const NVSDK_NGX_FeatureCommonInfo*info){
 ++calls;
 if(app!=expectedApp||std::wstring(path)!=L"game data"||device!=expected||version!=21||!info||info->LoggingInfo!=expectedLogger||info->InternalData!=expectedOpaque){argumentError=true;return -5;}
 providerReady=hostReady;return hostReady?1:-2;
}
int D3D12_Init(unsigned long long app,const wchar_t* path,ID3D12Device*device,const NVSDK_NGX_FeatureCommonInfo*info,int version){return D3D12_Init_Ext(app,path,device,version,info);}
}
namespace D3D12Hooks{void HookDevice(ID3D12Device*){}}
namespace UpscalerInputsDx12{void Init(ID3D12Device*){++generalInit;}}
// @PRODUCTION@
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string mode=argv[1];ID3D12Device device,other;expected=&device;int opaque=17;expectedOpaque=&opaque;
 NVSDK_NGX_FeatureCommonInfo info{7,&opaque};
 const bool existing=mode.find("existing")!=std::string::npos,custom=mode.find("custom")!=std::string::npos;
 const bool repeated=mode.find("repeated")!=std::string::npos,different=mode.find("different")!=std::string::npos;
 const bool project=mode.starts_with("project")||mode.starts_with("with-project");
 const bool sr=mode.find("sr-enabled")!=std::string::npos;
 expectedApp=project?0x1337:42;Config::Instance()->DLSSEnabled.value=sr;
 if(existing){State::Instance().nvngxDx12Inited=true;D3D12Device=&device;}
 if(custom)State::Instance().activeFgNvngx=FGNvngxReplacement::Custom;
 auto invoke=[&](ID3D12Device* target){
  if(mode.starts_with("with-project"))return NVSDK_NGX_D3D12_Init_with_ProjectID("project",0,"5.0",L"game data",target,&info,21);
  if(mode.starts_with("project"))return NVSDK_NGX_D3D12_Init_ProjectID("project",0,"5.0",L"game data",target,21,&info);
  if(mode.starts_with("ext"))return NVSDK_NGX_D3D12_Init_Ext(42,L"game data",target,21,&info);
  return NVSDK_NGX_D3D12_Init(42,L"game data",target,&info,21);
 };
 auto result=invoke(&device);
 if(repeated||different){hostReady=true;expectedLogger=9;info.LoggingInfo=9;expected=different?&other:&device;result=invoke(expected);}
 const int expectedCalls=existing&&custom?0:(repeated||different)?(custom?1:2):1;
 const int expectedGeneral=existing?0:different&&!mode.starts_with("with-project")?2:1;
 const int expectedNative=sr?(existing&&mode.starts_with("with-project")?0:mode.starts_with("with-project")?1:(repeated||different)?2:1):0;
 if(result!=1||calls!=expectedCalls||generalInit!=expectedGeneral||nativeCalls!=expectedNative||argumentError||((repeated||different)&&!custom&&!providerReady)){
  std::cerr<<"public Init routing mismatch calls="<<calls<<" general="<<generalInit<<" native="<<nativeCalls<<" ready="<<providerReady<<" arguments="<<argumentError<<"\n";return 1;
 }
 std::cout<<"PASS "<<mode<<" provider_calls="<<calls<<" general_init_calls="<<generalInit<<"\n";
}
'''
    unit=out/'init.cpp';unit.write_text(fixture.replace('// @PRODUCTION@',production))
    cmd=['c++','-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',str(unit),'-o',str(out/'init')]
    c=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr);rows=[]
    cases=[variant+'-'+scenario for variant in ['normal','ext','project','with-project'] for scenario in ['first','existing','repeated','existing-custom','repeated-custom','different','repeated-sr-enabled']]
    if c.returncode:print(c.stderr)
    else:
        for case in cases:
            r=subprocess.run([str(out/'init'),case],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'},timeout=10)
            rows.append(dict(case=case,exit_code=r.returncode,output=r.stdout+r.stderr));print(rows[-1])
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=c.returncode,command=cmd,cases=rows,
        production_sha256=hashlib.sha256(production.encode()).hexdigest(),production_functions=names,
        windows_executed=False,gpu_executed=False,boundaries='Four complete production public Init exports; counted provider/core/native boundaries, no real host or GPU.'),indent=2))
    return int(c.returncode!=0 or any(r['exit_code'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
