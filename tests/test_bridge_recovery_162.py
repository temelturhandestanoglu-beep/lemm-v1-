#!/usr/bin/env python3
"""Replay unchanged production failure/recovery methods at D3D/Present boundaries."""
import argparse, pathlib, subprocess, os

def block(text, marker):
    start=text.index(marker); end=text.index('{',start)+1; depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[1]);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
s=(a.repo/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
if 'HRESULT Dx11wDx12SC::_BridgeFailure(' in s:
    code=block(s,'HRESULT Dx11wDx12SC::_BridgeFailure(')+'\n'+block(s,'bool Dx11wDx12SC::_RecoverCopyTimeline()')
else:
    # Original shipping lambda is replayed with its boundary setup, not reimplemented.
    lam=block(s,'    const auto presentReal = [&](const char* step)')
    code='HRESULT Dx11wDx12SC::_BridgeFailure(UINT SyncInterval,UINT Flags,const char* step){bool dx11HudfixPresent=false;'+lam+'; return presentReal(step);}\nbool Dx11wDx12SC::_RecoverCopyTimeline(){return true;}'
present=block(s,'HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present(')
tail=present[present.index('    if (dx11HudfixPresent)',present.index('    _presentReturnedMs = Util::MillisecondsNow();')):]
code+='\nHRESULT Dx11wDx12SC::PresentTail(HRESULT result)'+ '{ bool dx11HudfixPresent=true;[[maybe_unused]] UINT SyncInterval=0,Flags=0;namespace Drop=Lemmylevni::Telemetry::FrameDrop;auto finishTrace=[](HRESULT hr,Drop::Failure=Drop::Failure::None){return hr;};\n'+tail
unit=r'''
#include "with_dx12/BridgeCopyPolicy.h"
#include "telemetry/FrameDropTrace.h"
#include "diagnostics/BridgeStall116.h" // 1.1.6 G4: bridge state for the STALL line
#include <cstdint>
#include <climits>
#include <iostream>
#include <stdexcept>
using HRESULT=int;using UINT=unsigned;using UINT64=uint64_t;
constexpr HRESULT S_OK=0,DXGI_ERROR_DEVICE_REMOVED=-1,DXGI_ERROR_WAS_STILL_DRAWING=-2,DXGI_ERROR_DEVICE_RESET=-3,DXGI_ERROR_DEVICE_HUNG=-4;
constexpr UINT DXGI_PRESENT_DO_NOT_WAIT=8;
#define FAILED(v) ((v)<0)
#define SUCCEEDED(v) ((v)>=0)
static unsigned logs=0;static uint64_t now=0;
#define LOG_WARN(...) (++logs)
#define LOG_ERROR(...) (++logs)
#define LOG_INFO(...) (++logs)
uint64_t GetTickCount64(){return now;}
struct Device{HRESULT reason=0;HRESULT GetDeviceRemovedReason(){return reason;}};
struct Fence{uint64_t completed=0;uint64_t GetCompletedValue(){return completed;}};
struct Queue{HRESULT result=0;unsigned signals=0;HRESULT Signal(Fence*,UINT64){++signals;return result;}};
struct Swap{unsigned calls=0;UINT lastFlags=0;HRESULT result=0;HRESULT Present(UINT,UINT flags){++calls;lastFlags=flags;return result;}};
namespace Hudfix_Dx11{unsigned ended=0;void PresentEnd(){++ended;}}
namespace Util{void GetDeviceRemovedReason(Device*){}}
namespace AmdPresentExperimental{void Bypass(Swap*){}}
struct Dx11wDx12SC{
 Device* _dx11Device=nullptr;Device* _dx12Device=nullptr;Swap* _real=nullptr;Swap* _fgSwapChain=nullptr;Queue* _dx12CommandQueue=nullptr;Fence* _copyFence=nullptr;
 uint64_t _copyFenceValue=0;unsigned _presentFallbacks=0;bool _fgSizeDiffers=false;unsigned resizes=0;
 BridgeCopy::Recovery _bridgeRecovery;BridgeCopy::Timeline _copyTimeline;
 bool _ResizeFgToReal(){++resizes;return false;}
 HRESULT _BridgeFailure(UINT,UINT,const char*);bool _RecoverCopyTimeline();
 HRESULT PresentTail(HRESULT);unsigned advances=0;void _AdvanceFakeBackBufferIndex(){++advances;}
};
// METHODS
void require(bool b,const char* m){if(!b)throw std::runtime_error(m);}
int main(){try{
 Dx11wDx12SC sc;Device d11,d12;Swap real;Queue queue;Fence fence;
 sc._dx11Device=&d11;sc._dx12Device=&d12;sc._real=&real;sc._copyFence=&fence;sc._dx12CommandQueue=&queue;
 for(now=0;now<100000;++now){auto result=sc._BridgeFailure(1,0,"copy");require(result==DXGI_ERROR_WAS_STILL_DRAWING,"healthy failure must never fabricate removal or successful hidden receipt");}
 require(logs<=20,"per-frame failures must not log per frame");
 require((real.lastFlags&DXGI_PRESENT_DO_NOT_WAIT)!=0,"hidden fallback drain must remain nonblocking");
 d12.reason=DXGI_ERROR_DEVICE_RESET;
 require(sc._BridgeFailure(0,0,"copy")==DXGI_ERROR_DEVICE_RESET,"actual device health HRESULT propagated");
 d12.reason=0;d11.reason=DXGI_ERROR_DEVICE_REMOVED;
 require(sc._BridgeFailure(0,0,"copy")==DXGI_ERROR_DEVICE_REMOVED,"actual D3D11 loss propagated");
 d11.reason=0;sc._bridgeRecovery.Succeeded();sc._fgSizeDiffers=true;logs=0;sc.resizes=0;
 for(now=0;now<20000;++now)sc._BridgeFailure(0,0,"size");
 require(sc.resizes==6&&logs<=12,"size repair attempts follow bounded cooldown");
 sc._bridgeRecovery.Succeeded();Hudfix_Dx11::ended=0;
 require(sc.PresentTail(-14)==DXGI_ERROR_WAS_STILL_DRAWING&&sc.advances==0&&Hudfix_Dx11::ended==1,"healthy failed FG Present retains route with one Hudfix end");
 require(sc.PresentTail(S_OK)==S_OK&&sc.advances==1&&Hudfix_Dx11::ended==2,"successful visible Present advances once and ends Hudfix once");
 std::cout<<"PASS production bridge recovery/health/hidden receipt\n";
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''.replace('// METHODS',code)
cpp=a.out/'recovery.cpp';cpp.write_text(unit);exe=a.out/'recovery'
subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(pathlib.Path(__file__).resolve().parents[1]/'OptiScaler'),str(cpp),'-o',str(exe)],check=True)
raise SystemExit(subprocess.run([str(exe)],env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'}).returncode)
