#!/usr/bin/env python3
"""Run complete production D3D12 Init/Init_Ext exports with counted SDK boundaries."""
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
    production=function(src,'NVSDK_NGX_D3D12_Init_Ext')+'\n'+function(src,'NVSDK_NGX_D3D12_Init')
    fixture=r'''
#include <cstring>
#include <iostream>
#include <string>
#define NVSDK_NGX_API
#define LOG_FUNC(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
using NVSDK_NGX_Result=int;using NVSDK_NGX_Version=int;
constexpr int NVSDK_NGX_Result_Success=1;
struct ID3D12Device{};struct NVSDK_NGX_FeatureCommonInfo{int LoggingInfo=0;};
enum class FGNvngxReplacement{None,Custom,Daniel};
struct State{
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;
 bool nvngxDx12Inited=false;unsigned long long NVNGX_ApplicationId=0;std::wstring NVNGX_ApplicationDataPath;
 int NVNGX_Version=0,NVNGX_Logger=0;NVSDK_NGX_FeatureCommonInfo*NVNGX_FeatureInfo=nullptr;
 ID3D12Device* currentD3D12Device=nullptr;static State& Instance(){static State s;return s;}
};
struct Flag{bool value_or_default(){return false;}};
struct Config{Flag DLSSEnabled,UseGenericAppIdWithDlss;static Config* Instance(){static Config c;return &c;}};
bool _skipInit=false;constexpr unsigned long long app_id_override=100;
ID3D12Device*D3D12Device=nullptr;int calls=0,generalInit=0;ID3D12Device*expected=nullptr;
void UpdateInitPaths(NVSDK_NGX_FeatureCommonInfo*){}
struct ScopedInitDx12{bool old=_skipInit;ScopedInitDx12(){_skipInit=true;}~ScopedInitDx12(){_skipInit=old;}};
namespace NVNGXProxy{
void*NVNGXModule(){return nullptr;}void InitNVNGX(){}void SetDx12Inited(bool){}
int Ext(unsigned long long,const wchar_t*,ID3D12Device*,int,const NVSDK_NGX_FeatureCommonInfo*){return 1;}
int Init(unsigned long long,const wchar_t*,ID3D12Device*,const NVSDK_NGX_FeatureCommonInfo*,int){return 1;}
auto D3D12_Init_Ext(){return &Ext;}auto D3D12_Init(){return &Init;}
}
namespace Nvngx_FG{
int D3D12_Init_Ext(unsigned long long app,const wchar_t* path,ID3D12Device*device,int version,const NVSDK_NGX_FeatureCommonInfo*info){
 ++calls;if(app!=42||std::wstring(path)!=L"game data"||device!=expected||version!=21||!info||info->LoggingInfo!=7)return -5;
 return -2; // delayed bootstrap, independent of the SR core
}
int D3D12_Init(unsigned long long app,const wchar_t* path,ID3D12Device*device,const NVSDK_NGX_FeatureCommonInfo*info,int version){
 return D3D12_Init_Ext(app,path,device,version,info);
}
}
namespace D3D12Hooks{void HookDevice(ID3D12Device*){}}
namespace UpscalerInputsDx12{void Init(ID3D12Device*){++generalInit;}}
// @PRODUCTION@
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string mode=argv[1];ID3D12Device device;expected=&device;NVSDK_NGX_FeatureCommonInfo info{7};
 bool existing=mode.find("existing")!=std::string::npos,custom=mode.find("custom")!=std::string::npos;
 if(existing){State::Instance().nvngxDx12Inited=true;D3D12Device=&device;}
 if(custom)State::Instance().activeFgNvngx=FGNvngxReplacement::Custom;
 auto result=mode.starts_with("ext")?NVSDK_NGX_D3D12_Init_Ext(42,L"game data",&device,21,&info):
  NVSDK_NGX_D3D12_Init(42,L"game data",&device,&info,21);
 const auto expectedCalls=existing&&custom?0:1;
 if(result!=1||calls!=expectedCalls||generalInit!=(existing?0:1)){
  std::cerr<<"provider Init was suppressed or general SR initialization was repeated: "<<calls<<","<<generalInit<<"\n";return 1;
 }
 std::cout<<"PASS "<<mode<<"\n";
}
'''
    unit=out/'init.cpp';unit.write_text(fixture.replace('// @PRODUCTION@',production))
    cmd=['c++','-std=c++20','-O1','-fsanitize=address,undefined','-fno-pie','-no-pie',str(unit),'-o',str(out/'init')]
    c=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr);rows=[]
    if c.returncode:print(c.stderr)
    else:
        for case in ['ext-existing','normal-existing','ext-first','normal-first','ext-existing-custom','normal-existing-custom']:
            r=subprocess.run([str(out/'init'),case],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'},timeout=10)
            rows.append(dict(case=case,exit_code=r.returncode,output=r.stdout+r.stderr));print(rows[-1])
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=c.returncode,cases=rows,
        production_sha256=hashlib.sha256(production.encode()).hexdigest(),windows_executed=False,gpu_executed=False),indent=2))
    return int(c.returncode!=0 or any(r['exit_code'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
