#!/usr/bin/env python3
"""Execute native factory-result blocks before Opti wraps their COM results.

The actual five production call/return blocks run against counted DXGI and
binding boundaries. This checks integration, not Windows/GPU presentation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (args.repo / 'OptiScaler/hooks/DxgiFactory_Hooks.cpp').read_text()
    helper=''
    if 'static void BindDanielNativeResult(' in source:
        start=source.index('static void BindDanielNativeResult(')
        end=source.index('{',start)+1;depth=1
        while depth:
            depth+=(source[end]=='{')-(source[end]=='}');end+=1
        helper=source[start:end]
    patterns = {
        'legacy-fallback': r'fgScResult\s*=\s*o_CreateSwapChain\(realFactory, dx12Queue, &fgDesc, &fgSwapChain\)',
        'legacy-native': r'result\s*=\s*o_CreateSwapChain\(realFactory, pDevice, &localDesc, ppSwapChain\)',
        'hwnd-fallback': r'fgScResult\s*=\s*o_CreateSwapChainForHwnd\(realFactory, dx12Queue, hWnd, &fgDesc,',
        'hwnd-native': r'result\s*=\s*o_CreateSwapChainForHwnd\(realFactory, pDevice, hWnd, &localDesc,',
        'core-window': r'result\s*=\s*o_CreateSwapChainForCoreWindow\(realFactory, pDevice, pWindow, &localDesc,',
    }
    stack, pairs = [], []
    for pos, character in enumerate(source):
        if character == '{':
            stack.append(pos)
        elif character == '}':
            pairs.append((stack.pop(), pos + 1))
    blocks = {}
    for name, pattern in patterns.items():
        matches = list(re.finditer(pattern, source))
        fallback = name.endswith('fallback')
        assert len(matches) in ((1,) if fallback else (1, 2)), (name, len(matches))
        pos = matches[0].start()
        start, end = min((pair for pair in pairs if pair[0] < pos < pair[1]), key=lambda pair: pair[1] - pair[0])
        if fallback:
            # Include the real QI/association tail after native fallback. The
            # bridge retains that queried interface, which can be a tearoff.
            _, parent_end = min((pair for pair in pairs if pair[0] < start and end < pair[1]),
                                key=lambda pair: pair[1] - pair[0])
            end = parent_end - 1
        elif len(matches) == 2:
            retry_pos = matches[1].start()
            retry_start, retry_end = min(
                (pair for pair in pairs if pair[0] < retry_pos < pair[1]), key=lambda pair: pair[1] - pair[0])
            assert start < retry_start < retry_end < end, name
            assert 'if (FAILED(result)' in source[matches[0].end():retry_start], name
            assert 'BindDanielNativeResult(' in source[retry_end:end], name
        blocks[name] = source[start:end]
    code = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
using HRESULT=std::int32_t;
using UINT=unsigned;
constexpr HRESULT S_OK=0,E_FAIL=static_cast<HRESULT>(0x80004005u);
#define SUCCEEDED(hr) ((hr)>=0)
#define FAILED(hr) ((hr)<0)
#define LOG_WARN(...) ((void)0)
struct IUnknown {int id;};
enum class FGNvngxReplacement{Daniel};
struct State{FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;
 bool SCAllowTearing=false,realExclusiveFullscreen=false;UINT SCLastFlags=0;
 static State& Instance(){static State value;return value;}};
namespace Util{bool CheckForRealObject(const char*,IUnknown*,IUnknown**){return false;}}
struct Chain:IUnknown {HRESULT QueryInterface(int,void**);};
using IDXGISwapChain=Chain;using IDXGISwapChain1=Chain;
#define IID_PPV_ARGS(out) 0,reinterpret_cast<void**>(out)
struct Desc{UINT Flags;std::int32_t Windowed;};
constexpr UINT DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING=2048;
struct ScopedSkipParentWrapping{};
struct ScopedSkipDxgiLoadChecks{};
namespace sim {
HRESULT hr=S_OK; bool output=true; Chain chain{{17}};
HRESULT queryHr=S_OK;bool queryOutput=true;Chain alias{{18}};
IUnknown queue{1},other{2}; int native=0,bindings=0;
IUnknown* used=nullptr; Chain* bound=nullptr; IUnknown* boundQueue=nullptr;
std::vector<char> events;
}
HRESULT Chain::QueryInterface(int,void** out){sim::events.push_back('Q');
 *out=SUCCEEDED(sim::queryHr)&&sim::queryOutput?&sim::alias:nullptr;return sim::queryHr;}
HRESULT Native(IUnknown* queue,Chain** out){
 ++sim::native;sim::events.push_back('N');sim::used=queue;
 *out=sim::output?&sim::chain:nullptr;return sim::hr;
}
HRESULT o_CreateSwapChain(void*,IUnknown* d,Desc*,Chain** out){return Native(d,out);}
HRESULT o_CreateSwapChainForHwnd(void*,IUnknown* d,void*,Desc*,Desc*,void*,Chain** out){return Native(d,out);}
HRESULT o_CreateSwapChainForCoreWindow(void*,IUnknown* d,void*,Desc*,void*,Chain** out){return Native(d,out);}
namespace DanielSwapchainInterop {
// This fixture isolates native call/return ordering. NR admission and the
// launch-frozen selector execute in test_daniel_swapchain_interop.py.
bool Wanted(){return State::Instance().activeFgNvngx==FGNvngxReplacement::Daniel;}
void Bind(Chain* chain,IUnknown* queue){++sim::bindings;sim::events.push_back('B');sim::bound=chain;sim::boundQueue=queue;}
}
// @HELPER@
void Require(bool b,const char* text){if(!b){std::fprintf(stderr,"FAIL %s\n",text);std::exit(1);}}
void Run(const std::string& path){
 void* realFactory=nullptr;void* hWnd=nullptr;void* pWindow=nullptr;void* pRestrictToOutput=nullptr;
 IUnknown* pDevice=&sim::queue;IUnknown* dx12Queue=&sim::other;
 Desc originalDesc{},originalFullscreenDesc{},localDesc{},fgDesc{},localFullscreenDesc{};
 Desc* pDesc=&originalDesc;Desc* pFullscreenDesc=&originalFullscreenDesc;
 std::memcpy(&localDesc,pDesc,sizeof(localDesc));
 std::memcpy(&localFullscreenDesc,pFullscreenDesc,sizeof(localFullscreenDesc));
 Chain* created=nullptr;Chain** ppSwapChain=&created;Chain* fgSwapChain=nullptr;Chain* fgSwapChain1=nullptr;
 Chain* fgSwapChain4=nullptr;
 HRESULT result=E_FAIL,fgScResult=E_FAIL;
 bool fgSwapChainIsRealFG=true;
 @BLOCKS@
 const bool fallback=path.find("fallback")!=std::string::npos;
 const bool nativeSuccess=SUCCEEDED(sim::hr)&&sim::output;
 const bool expect=nativeSuccess&&(!fallback||(SUCCEEDED(sim::queryHr)&&sim::queryOutput));
 Require(sim::native==1,"native creation must run exactly once");
 Require(sim::bindings==(expect?1:0),"only a successful nonempty native result must bind");
 if(expect){Require(sim::bound==(fallback?&sim::alias:&sim::chain),
                   "must bind the exact native endpoint retained by the wrapper/bridge");
 Require(sim::boundQueue==sim::used,"must bind exact creation queue, never global/current queue");
 Require(sim::events==(fallback?std::vector<char>{'N','Q','B'}:std::vector<char>{'N','B'}),
         "binding must follow native creation and the bridge's alias query");}
 else Require(sim::events==(fallback&&nativeSuccess?std::vector<char>{'N','Q'}:std::vector<char>{'N'}),
              "failed native creation/alias query must not publish a queue");
 Require((path.find("fallback")!=std::string::npos?fgScResult:result)==sim::hr,"HRESULT changed");
}
int main(int argc,char** argv){
 if(argc!=3)return 2;std::string mode=argv[2];
 if(mode=="error")sim::hr=E_FAIL;
 if(mode=="empty")sim::output=false;
 if(mode=="error-empty"){sim::hr=E_FAIL;sim::output=false;}
 if(mode=="query-error")sim::queryHr=E_FAIL;
 if(mode=="query-empty")sim::queryOutput=false;
 Run(argv[1]);std::printf("PASS %s %s\n",argv[1],argv[2]);
}
'''
    branches = []
    for name, block in blocks.items():
        branches.append(('if' if not branches else 'else if') + '(path=="' + name + '"){' + block + '}')
    unit = out / 'native_factory_binding.cpp'
    unit.write_text(code.replace('// @HELPER@',helper).replace('@BLOCKS@', '\n'.join(branches) + '\nelse Require(false,"unknown path");'))
    binary = out / 'native_factory_binding'
    command = ['c++', '-std=c++20', '-g', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie', str(unit), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout + built.stderr)
    cases = []
    if built.returncode:
        print(built.stderr)
    else:
        for name in blocks:
            modes=('success', 'error', 'empty', 'error-empty')
            if name.endswith('fallback'): modes+=('query-error','query-empty')
            for mode in modes:
                run = subprocess.run([str(binary), name, mode], capture_output=True, text=True, timeout=10, env={**os.environ, 'ASAN_OPTIONS':'detect_leaks=0'})
                cases.append({'case':name+'-'+mode, 'exit_code':run.returncode, 'output':run.stdout+run.stderr})
                print(name, mode, run.returncode, (run.stdout+run.stderr).strip())
    (out / 'results.json').write_text(json.dumps({'compile_exit_code':built.returncode, 'cases':cases, 'production_blocks':{name:hashlib.sha256(block.encode()).hexdigest() for name,block in blocks.items()}, 'windows_executed':False, 'gpu_executed':False}, indent=2)+'\n')
    return int(built.returncode != 0 or any(case['exit_code'] for case in cases))


if __name__ == '__main__':
    raise SystemExit(main())
