#!/usr/bin/env python3
"""Check real D3D11 source selection/release against actual D3D12 FG cleanup."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from test_daniel_pending_retirement import compose, function


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture, methods = compose(repo)
    feature = r'''
static int sourceDestroyed=0,inputResets=0,nativeReleases=0;
struct Feature{unsigned width=1920,height=1080;~Feature(){++sourceDestroyed;}
    bool IsInited(){return true;}unsigned DisplayWidth(){return width;}unsigned DisplayHeight(){return height;}};
struct DLSSG_Dx12;
'''
    fixture = fixture.replace('struct State{', feature+'\nstruct State{Feature* currentFeature=nullptr;'
        'UINT64 frameCount=20;struct{struct{unsigned Width=1920,Height=1080;}BufferDesc;}currentSwapchainDesc;')
    assert 'DLSSG_Common* currentFG=nullptr;' in fixture
    fixture = fixture.replace('DLSSG_Common* currentFG=nullptr;', 'DLSSG_Dx12* currentFG=nullptr;')
    fixture = fixture.replace('struct Config{', 'struct Config{Opt<bool>DLSSEnabled{true},Dx11DelayedInit{false};')
    fixture += r'''
#include <iostream>
#include <thread>
#include <stdexcept>
#define NVSDK_NGX_API
#define DLSS_MOD_ID_OFFSET 1000000
// Suppress the legacy fixed delay, which is unrelated to release admission.
static bool shutdown=true;
namespace UpscalerInputsDx11wDx12{void Reset(){++inputResets;}}
namespace NVNGXProxy{
NVSDK_NGX_Result Release(NVSDK_NGX_Handle*){++nativeReleases;return NVSDK_NGX_Result_Success;}
auto D3D11_ReleaseFeature(){return &Release;}
}
struct Context{std::unique_ptr<Feature>feature;UINT64 lastEvalFrame=20;};
static std::map<unsigned,Context>Dx11Contexts;
void Check(bool yes,const char* message){if(!yes)throw std::runtime_error(message);}
'''
    path = repo/'OptiScaler/inputs/NVNGX_DLSS_Dx11.cpp'
    source = path.read_text()
    production = '\n'.join(function(source, signature) for signature in
        ['static bool IsFGSourceFeature(', 'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D11_ReleaseFeature('])
    fixture += production+r'''
void Run(const std::string& name){
    DLSSG_Dx12 fg;auto& state=State::Instance();
    state.activeFgNvngx=FGNvngxReplacement::Daniel;state.currentFG=&fg;
    const unsigned sourceId=DLSS_MOD_ID_OFFSET+1;
    Dx11Contexts[sourceId].feature=std::make_unique<Feature>();
    auto* source=Dx11Contexts[sourceId].feature.get();state.currentFeature=source;
    NVSDK_NGX_Handle handle{sourceId};
    const bool secondary=name=="secondary-off-refused",native=name=="native-off-refused",null=name=="null";
    if(secondary){handle.Id=sourceId+1;Dx11Contexts[handle.Id].feature=std::make_unique<Feature>();
        Dx11Contexts[handle.Id].feature->width=1280;Dx11Contexts[handle.Id].feature->height=720;}
    if(native)handle.Id=42;
    fg._renderUI=std::make_unique<Probe>();Check(fg.TrySetOptions(true),"fixture on failed");
    const auto calls=sim::calls.size();
    const bool retry=name=="source-retry",busy=name=="source-busy";
    sim::failFullOff=name.find("off-refused")!=std::string::npos||retry;fg._optionsBusy=busy;
    const bool refused=(sim::failFullOff||busy)&&!secondary&&!native;
    const auto call=[&]{return NVSDK_NGX_D3D11_ReleaseFeature(null?nullptr:&handle);};
    const auto result=call();
    std::cout<<"case="<<name<<" result="<<static_cast<unsigned>(result)<<" sources="<<Dx11Contexts.size()
        <<" source_destroyed="<<sourceDestroyed<<" sdk_on="<<sim::sdkOn<<" input_resets="<<inputResets<<'\n';
    Check(result==(refused?NVSDK_NGX_Result_FAIL_Denied:NVSDK_NGX_Result_Success),"wrong public release result");
    if(refused||secondary||native||null){
        Check(Dx11Contexts.contains(sourceId)&&state.currentFeature==source&&state.currentFG==&fg,
              "refused/unrelated release lost FG source");
        Check(!state.fgChanged&&!state.clearCapturedHudlesses&&inputResets==0&&fg._renderUI&&sim::sdkOn,
              "refused/unrelated release changed FG source inputs/helpers");
        Check(sourceDestroyed==(secondary?1:0),"refused release destroyed source feature");
        if(secondary||native||null)Check(sim::calls.size()==calls,"unrelated release entered FG cleanup");
        Check(nativeReleases==(native?1:0),"native passthrough changed");
    }else{
        Check(!Dx11Contexts.contains(sourceId)&&state.currentFeature==nullptr&&sourceDestroyed==1,
              "successful release retained source feature");
        Check(!sim::sdkOn&&!fg._renderUI&&state.fgChanged&&state.clearCapturedHudlesses&&inputResets==1,
              "successful release did not retire FG/reset inputs");
    }
    sim::failFullOff=false;fg._optionsBusy=false;
    if(retry){Check(call()==NVSDK_NGX_Result_Success,"retry did not recover");
        Check(Dx11Contexts.empty()&&sourceDestroyed==1&&inputResets==1&&!sim::sdkOn,"retry cleanup count wrong");}
    state.currentFeature=nullptr;Dx11Contexts.clear();
}
int main(int argc,char**argv){try{if(argc!=2)return 2;Run(argv[1]);return 0;}
    catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
'''
    unit=out/'dx11_ngx.cpp';unit.write_text(fixture);binary=out/'dx11_ngx'
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter','-Wno-unused-variable',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread',
             '-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/streamline'),
             '-I'+str(repo/'external/nvngx_dlss_sdk'),str(unit),'-o',str(binary)]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr)
    cases=['source-success','source-off-refused','source-busy','source-retry','secondary-off-refused','native-off-refused','null']
    records=[]
    if built.returncode:print(built.stderr)
    else:
        for name in cases:
            run=subprocess.run([str(binary),name],capture_output=True,text=True,timeout=15,
                               env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            row=dict(case=name,exit_code=run.returncode,output=run.stdout+run.stderr);records.append(row)
            (out/(name+'.log')).write_text(row['output']);print(name,run.returncode,row['output'].strip(),flush=True)
    paths=[path,repo/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp']
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=built.returncode,command=command,cases=records,
        production_sha256={str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        extracted_sha256=hashlib.sha256((production+'\n'+'\n'.join(methods)).encode()).hexdigest(),
        windows_executed=False,gpu_executed=False,real_host_executed=False,
        scope='Actual D3D11 source selection/release with actual Common/Dx12 FG cleanup; external SDK/graphics modeled. '
              'Legacy release sleeps suppressed using the existing shutdown flag. No GPU completion claim.'),indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))


if __name__=='__main__':raise SystemExit(main())
