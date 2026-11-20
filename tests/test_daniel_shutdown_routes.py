#!/usr/bin/env python3
"""Exercise complete production D3D12 shutdown admission/cleanup with counted boundaries."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path

def body(src,signature):
    start=src.index(signature);end=src.index('{',start)+1;depth=1
    while depth:depth+=(src[end]=='{')-(src[end]=='}');end+=1
    return src[start:end]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    src=(root/'OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp').read_text()
    signatures=['NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown(',
                'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown1(']
    if 'static NVSDK_NGX_Result ShutdownDx12Common(' in src:signatures.insert(0,'static NVSDK_NGX_Result ShutdownDx12Common(')
    if 'static NVSDK_NGX_Result PrepareDanielDx12Shutdown(' in src:signatures.insert(0,'static NVSDK_NGX_Result PrepareDanielDx12Shutdown(')
    production='\n'.join(body(src,signature) for signature in signatures)
    fixture=r'''
#include <iostream>
#include <string>
#include <mutex>
#include <framegen/dlssg/DanielOptionsCache.h>
#define NVSDK_NGX_API
using NVSDK_NGX_Result=int;constexpr int NVSDK_NGX_Result_Success=1;
constexpr int NVSDK_NGX_Result_FAIL_Denied=-4;
struct ID3D12Device{};
enum class FGNvngxReplacement{None,Custom,Daniel};enum class FGInput{Upscaler,Other};enum class FGOutput{DLSSG,XeFG};enum class Upscaler{DLSS};enum class API{DX12};
static int localFeatureStops=0,fgStops=0,fgDestroys=0,nativeStops=0,nativeStops1=0,providerStops=0,providerStops1=0;
static int providerResult=1,providerAdmission=1,providerChecks=0;static bool providerClosed=false,nativeInited=true;
static ID3D12Device* providerDevice=nullptr;
struct Feature{virtual ~Feature()=default;Upscaler GetUpscalerType(){return Upscaler::DLSS;}API Api(){return API::DX12;}};
struct DLSSFeatureDx12:Feature{void Shutdown(ID3D12Device*){++localFeatureStops;}};
struct FG{bool Shutdown(){++fgStops;return true;}void DestroyFGContext(){++fgDestroys;}
 bool TryDestroyFGContext(){DestroyFGContext();return true;}};
struct State{
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;FGInput activeFgInput=FGInput::Upscaler;
 FGOutput activeFgOutput=FGOutput::DLSSG;
 bool nvngxDx12Inited=true,isShuttingDown=false,clearCapturedHudlesses=false;
 Feature* currentFeature=nullptr;FG* currentFG=nullptr;
 static State& Instance(){static State state;return state;}
};
struct Flag{bool value_or_default(){return true;}};
struct Config{Flag DLSSEnabled;static Config*Instance(){static Config cfg;return &cfg;}};
static ID3D12Device*D3D12Device=nullptr;static bool shutdown=false;
namespace NVNGXProxy{
 bool IsDx12Inited(){return nativeInited;}void SetDx12Inited(bool value){nativeInited=value;}
 int Stop(){++nativeStops;return 1;}int Stop1(ID3D12Device*,unsigned*){++nativeStops1;return 1;}
 auto D3D12_Shutdown(){return &Stop;}auto D3D12_Shutdown1(){return &Stop1;}
}
namespace Nvngx_FG{
 int Validate(ID3D12Device*device){return device&&device!=providerDevice?-3:providerAdmission;}
 int D3D12_ValidateDanielShutdown(ID3D12Device*device,const void** sessionIdentity=nullptr){
  ++providerChecks;if(sessionIdentity)*sessionIdentity=providerDevice;return Validate(device);}
 int Stop(ID3D12Device*device){const auto result=Validate(device);if(result!=1)return result;providerClosed=true;return providerResult;}
 int D3D12_Shutdown(){++providerStops;return Stop(nullptr);}
 int D3D12_Shutdown1(ID3D12Device*device){++providerStops1;return Stop(device);}
}
// @PRODUCTION@
int main(int argc,char**argv){
 if(argc!=2)return 2;const std::string test=argv[1];ID3D12Device device,other;DLSSFeatureDx12 feature;FG fg;
 D3D12Device=providerDevice=&device;auto& state=State::Instance();state.currentFeature=&feature;state.currentFG=&fg;
 const bool typed=test.starts_with("typed"),custom=test.find("custom")!=std::string::npos,none=test.find("none")!=std::string::npos;
 const bool wrong=test.find("wrong-device")!=std::string::npos,busy=test.find("busy")!=std::string::npos,failed=test.find("failure")!=std::string::npos;
 const bool terminal=test.find("terminal")!=std::string::npos;
 if(custom)state.activeFgNvngx=FGNvngxReplacement::Custom;if(none)state.activeFgNvngx=FGNvngxReplacement::None;
 if(busy)providerAdmission=-4;if(failed)providerResult=-5;if(terminal)providerAdmission=-5;
 if(test.find("exit")!=std::string::npos)state.isShuttingDown=true;
 const auto result=typed?NVSDK_NGX_D3D12_Shutdown1(wrong?&other:&device):NVSDK_NGX_D3D12_Shutdown();
 const bool reject=!custom&&!none&&(wrong||busy||failed);
 const int expectedResult=reject?(wrong?-3:busy?-4:providerResult):1;
 bool valid=result==expectedResult;
 if(reject){
  valid=valid&&D3D12Device==&device&&state.nvngxDx12Inited&&!shutdown&&state.currentFeature==&feature&&state.currentFG==&fg&&!state.clearCapturedHudlesses;
  valid=valid&&nativeInited&&!nativeStops&&!nativeStops1&&!localFeatureStops&&providerChecks==1;
  // S12 ordering ruling: preflight failures leave FG untouched. A new host
  // failure after accepted local off preserves SR state but does not re-enable
  // FG. The old infallible model collapsed these distinct failure points.
  const bool late=failed&&!terminal;
  valid=valid&&fgDestroys==(late?1:0)&&fgStops==0&&providerClosed==late;
  valid=valid&&providerStops==(late&&!typed?1:0)&&providerStops1==(late&&typed?1:0);
 }else{
  valid=valid&&D3D12Device==nullptr&&!state.nvngxDx12Inited&&!shutdown&&state.currentFeature==nullptr&&state.clearCapturedHudlesses;
  valid=valid&&localFeatureStops==1&&(state.isShuttingDown?fgStops==1&&fgDestroys==0:fgDestroys==1&&fgStops==0);
  valid=valid&&providerStops==(none?0:typed&&!custom?0:1)&&providerStops1==(none?0:typed?1:0);
  valid=valid&&(state.isShuttingDown?nativeStops+nativeStops1==0:typed?nativeStops==0&&nativeStops1==1:nativeStops==1&&nativeStops1==0);
 }
 if(!valid){std::cerr<<"shutdown admission/cleanup mismatch public="<<result<<" provider_noarg="<<providerStops<<" provider_typed="<<providerStops1<<" native="<<nativeStops<<","<<nativeStops1<<" inited="<<state.nvngxDx12Inited<<" closed="<<providerClosed<<" local="<<localFeatureStops<<"\n";return 1;}
 std::cout<<"PASS "<<test<<"\n";
}
'''
    unit=out/'shutdown.cpp';unit.write_text(fixture.replace('// @PRODUCTION@',production))
    command=['c++','-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',
             '-I'+str(root/'OptiScaler'),'-I'+str(root/'external/streamline'),str(unit),'-o',str(out/'shutdown')]
    compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr);records=[]
    cases=['typed-wrong-device','typed-busy','typed-failure','direct-busy','direct-failure','typed-terminal-failure','direct-terminal-failure','typed-success','direct-success',
           'typed-success-exit','direct-success-exit','typed-custom','direct-custom','typed-custom-failure','direct-custom-failure','typed-none','direct-none']
    if compiled.returncode:print(compiled.stderr)
    else:
        for case in cases:
            run=subprocess.run([str(out/'shutdown'),case],capture_output=True,text=True,timeout=10,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr);records.append(record);(out/(case+'.log')).write_text(record['output']);print(record)
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=compiled.returncode,command=command,cases=records,
        production_sha256=hashlib.sha256(production.encode()).hexdigest(),production_signatures=signatures,
        windows_executed=False,gpu_executed=False,boundaries='Complete public Shutdown/Shutdown1/common cleanup; counted provider/native SR/global feature boundaries.',
        ordering_ruling='Wrong-device/live-handle/terminal preflight rejection leaves FG untouched. A later new host failure follows accepted local FG off, retains SR globals and is not undone by re-enable.'),indent=2)+'\n')
    return int(bool(compiled.returncode) or any(r['exit_code'] for r in records))
if __name__=='__main__':raise SystemExit(main())
