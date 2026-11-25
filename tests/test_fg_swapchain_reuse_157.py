#!/usr/bin/env python3
"""Execute actual FG CreateSwapchain reuse methods against a counted COM boundary."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from test_custom_fg_runtime import block

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    out=p.parse_args().out;out.mkdir(parents=True,exist_ok=False)
    text=(ROOT/'OptiScaler/framegen/IFGFeature_Dx12.cpp').read_text()
    methods='\n'.join(block(text,'bool IFGFeature_Dx12::'+name+'(') for name in ('CreateSwapchain','CreateSwapchain1'))
    header=(ROOT/'OptiScaler/framegen/IFGFeature_Dx12.h').read_text()
    factory_admission=block(header,'virtual bool CanEnterSwapchainFactory(')
    unit=r'''
#include "framegen/StreamlineInputGeneration.h"
#include <cstdio>
#include <initializer_list>
using HWND=int;constexpr int S_OK=0;
#define LOG_WARN(...)
#define LOG_INFO(...)
struct IDXGIFactory{};struct ID3D12CommandQueue{};struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC{};
struct DXGI_SWAP_CHAIN_DESC{int OutputWindow=1,BufferCount=2,Flags=0;struct{int Width=1920,Height=1080,Format=28;}BufferDesc;};
struct DXGI_SWAP_CHAIN_DESC1{int BufferCount=2,Width=1920,Height=1080,Format=28,Flags=0;};
struct IDXGISwapChain{int refs=1,adds=0,resize=0,result=0;void AddRef(){++refs;++adds;}void Release(){--refs;}
 int ResizeBuffers(int,int,int,int,int){++resize;return result;}};
using IDXGISwapChain1=IDXGISwapChain;
struct State{IDXGISwapChain*currentFGSwapchain=nullptr;static State&Instance(){static State s;return s;}};
struct Option{bool value=true;bool value_or_default(){return value;}};
struct Config{Option FGPreserveSwapChain;static Config*Instance(){static Config c;return &c;}};
struct IFGFeature_Dx12{
 StreamlineInputGeneration streamlineInputGeneration;
 // @ADMISSION@
 HWND _hwnd=1;int creates=0,releases=0;bool releaseResult=true;IDXGISwapChain other;
 bool ReleaseSwapchain(HWND){++releases;return releaseResult;}
 bool CreateSwapchainInternal(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**s){++creates;*s=&other;return true;}
 bool CreateSwapchain1Internal(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**s){++creates;*s=&other;return true;}
 bool CreateSwapchain(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**,bool);
 bool CreateSwapchain1(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**,bool);
};
// @METHODS@
int failures=0,checks=0;void check(bool b,const char*m){++checks;if(!b){++failures;std::printf("FAIL %s\n",m);}}
int main(){for(int api:{0,1})for(int scenario:{0,1,2,3,4,5}){
 IFGFeature_Dx12 fg;IDXGISwapChain current;State::Instance().currentFGSwapchain=&current;
 Config::Instance()->FGPreserveSwapChain.value=scenario<3;current.result=scenario==1?-1:0;
 const int hwnd=scenario==2?2:1;const bool ready=scenario>=4;fg.releaseResult=scenario!=5;
 IDXGISwapChain*out=nullptr;DXGI_SWAP_CHAIN_DESC d;d.OutputWindow=hwnd;DXGI_SWAP_CHAIN_DESC1 d1;
 const auto before=fg.streamlineInputGeneration.Get();
 const bool ok=api?fg.CreateSwapchain1(nullptr,nullptr,hwnd,&d1,nullptr,&out,ready):fg.CreateSwapchain(nullptr,nullptr,&d,&out,ready);
 check((fg.streamlineInputGeneration.Get()!=before)==ok,"only successful creation or resize renews the input generation");
 if(scenario==0){check(ok&&out==&current,"successful reuse returns current chain");check(current.refs==2&&current.adds==1,"caller gets one owned COM reference");if(current.adds)out->Release();check(current.refs==1,"caller release preserves provider owner");}
 if(scenario==1)check(!ok&&!out&&current.adds==0&&current.refs==1,"resize failure must not expose borrowed chain");
 if(scenario==2)check(ok&&out==&fg.other&&fg.creates==1&&!current.resize&&!current.adds,"foreign window gets independent chain");
 if(scenario==3)check(!ok&&!out&&!fg.creates&&!fg.releases,"unready replacement stays rejected");
 if(scenario==4)check(ok&&out==&fg.other&&fg.releases==1&&fg.creates==1,"ready replacement follows existing path");
 if(scenario==5)check(!ok&&!out&&fg.releases==1&&!fg.creates&&
   State::Instance().currentFGSwapchain==&current&&current.refs==1&&!current.adds&&!current.resize,
   "refused retirement preserves the existing chain and cannot start replacement");
 }std::printf("%d checks, %d failures; CPU COM boundary, no DXGI driver\n",checks,failures);return failures?1:0;}
'''.replace('// @METHODS@',methods).replace('// @ADMISSION@',factory_admission)
    source=out/'reuse.cpp';source.write_text(unit);command=['c++','-I',str(ROOT/'OptiScaler'),'-std=c++20','-g','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',str(source),'-o',str(out/'reuse')]
    build=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
    run=subprocess.run([str(out/'reuse')],capture_output=True,text=True) if not build.returncode else build
    (out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr)
    report=dict(passed=not build.returncode and not run.returncode,source_sha256=hashlib.sha256(text.encode()).hexdigest(),command=command,gpu_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
