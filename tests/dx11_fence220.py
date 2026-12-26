"""Compile and replay the actual four DX11 bridge waits with a deterministic event and fence."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1] / 'OptiScaler'
sc = (root / 'with_dx12/dx11_with_dx12_sc.cpp').read_text(encoding='utf-8-sig')
up = (root / 'upscalers/IFeature_Dx11wDx12.cpp').read_text(encoding='utf-8-sig')
helper = root / 'with_dx12/BridgeFence220.h'


def part(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def func(s):
    return part(sc, s, '\n}\n') + '\n}\n'


pieces = {
    'HELPER': helper.read_text() if helper.exists() else '',
    'PRESENT': func('bool WaitForQueueIdle('),
    'COPY': func('bool Dx11wDx12SC::_MarkPendingCopy(') + func('bool Dx11wDx12SC::_WaitForCopyAllocator('),
    'IDLE': func('bool Dx11wDx12SC::_WaitForCopyQueueIdle('),
    'UPSCALE': part(up, '    const auto allocatorFenceValue =', '    result = Dx12CommandAllocator[commandFrame]->Reset();'),
}
for name in ('ResizeBuffers', 'ResizeBuffers1'):
    body = part(sc, 'HRESULT STDMETHODCALLTYPE Dx11wDx12SC::' + name + '(', '\n}\n')
    pieces[name] = part(body, '    const auto bridgeWaitStart = GetTickCount64();', '    // With final-image NR,')
    assert body.index('_WaitForCopyQueueIdle(bridgeWaitStart)') < body.index('MenuOverlayDx::HoldForResize(true)') < body.index('_ReleaseInteropBackBuffers()')
cpp = r"""
#include <algorithm>
#include <cstdint>
#include <vector>
#include <cstdio>
#include <cassert>
using UINT64=uint64_t; using UINT=unsigned; using DWORD=uint32_t; using HANDLE=void*; using HRESULT=int;
constexpr HRESULT S_OK=0, DXGI_ERROR_DEVICE_REMOVED=-2, DXGI_ERROR_WAS_STILL_DRAWING=-3;
constexpr DWORD WAIT_OBJECT_0=0, WAIT_TIMEOUT=258, WAIT_FAILED=0xffffffff;
#define FAILED(x) ((x)<0)
template<class... T> void logit(T...){}
#define LOG_ERROR(...) logit(__VA_ARGS__)
#define LOG_WARN(...) logit(__VA_ARGS__)
struct State {
    uint64_t now=0, done=1;
    unsigned arms=0, calls=0, stale=0;
    bool regFail=false, waitFail=false, removed=false, late=false, stall=false, onArm=false;
    DWORD largest=0;
} s;
namespace Util { double MillisecondsNow(){return static_cast<double>(s.now);} }
uint64_t GetTickCount64(){return s.now;}
struct ID3D12Fence {
    UINT64 GetCompletedValue(){return s.done;}
    HRESULT SetEventOnCompletion(UINT64 goal, HANDLE h){
        assert(h && goal==2 && ++s.arms==1);
        if(s.onArm)s.done=2;
        return s.regFail?-1:0;
    }
};
struct ID3D12CommandQueue {HRESULT Signal(ID3D12Fence*, UINT64 n){assert(n==2);return 0;}};
DWORD WaitForSingleObject(HANDLE h, DWORD delay){
    assert(h && delay>0 && delay<=5000 && ++s.calls<6000);
    s.largest=std::max(s.largest,delay);
    if(s.waitFail)return WAIT_FAILED;
    if(s.stale){--s.stale;++s.now;return WAIT_OBJECT_0;}
    if(s.stall || s.late){s.now+=delay;if(s.late)s.done=2;return WAIT_TIMEOUT;}
    s.done=s.removed?UINT64_MAX:2;
    ++s.now;return WAIT_OBJECT_0;
}
@HELPER@
@PRESENT@
struct Dx11wDx12SC {
    ID3D12Fence f; ID3D12CommandQueue q;
    ID3D12Fence *_copyFence=&f, *Dx12Fence=&f;
    ID3D12CommandQueue* _dx12CommandQueue=&q;
    HANDLE _copyFenceEvent=this, Dx12FenceEvent=this;
    UINT64 _lastInteropCopyFenceValue=1, _copyFenceValue=1;
    std::vector<UINT64> _copyAllocatorFenceValues {2,1,0};
    UINT64 Dx12CommandAllocatorFenceValue[1]={2};
    UINT64 _unmarkedCopy=0, _timedOutCopy=0;
    bool _MarkPendingCopy();
    bool _WaitForCopyAllocator(UINT slot);
    bool _WaitForCopyQueueIdle(UINT64 started=GetTickCount64());
    bool upscale(){
        const UINT commandFrame=0;
        HRESULT result=0;
        (void)result;
@UPSCALE@
        return true;
    }
    HRESULT resize(bool synchronizeXeFGPresent){
@ResizeBuffers@
        return S_OK;
    }
    HRESULT resize1(bool synchronizeXeFGPresent){
@ResizeBuffers1@
        return S_OK;
    }
    bool probe(int path) {
        switch(path){
        case 0:return WaitForQueueIdle(&q,&f,this,_copyFenceValue);
        case 1:return _WaitForCopyAllocator(0);
        case 2:return _WaitForCopyQueueIdle();
        case 3:return upscale();
        case 4:return resize(false)==S_OK;
        case 5:return resize1(false)==S_OK;
        default:
            _lastInteropCopyFenceValue=0;
            _copyAllocatorFenceValues={0,0,0};
            return (path==6?resize(true):resize1(true))==S_OK;
        }
    }
};
@COPY@
@IDLE@
unsigned failed=0, total=0;
void check(int path,int kind,unsigned stale=0) {
    s={}; s.stale=stale;
    bool expected=false;
    switch(kind) {
    case 0:s.stale=1;s.stall=true;break;
    case 1:s.done=UINT64_MAX;break;
    case 2:s.removed=true;break;
    case 3:s.regFail=true;break;
    case 4:s.waitFail=true;break;
    case 5:s.stall=true;break;
    case 6:s.done=2;expected=true;break;
    case 7:s.late=true;expected=true;break;
    case 8:s.onArm=true;expected=true;break;
    case 9:expected=true;break;
    case 10:s.stale=5001;break;
    }
    Dx11wDx12SC b;
    const bool ok=b.probe(path);
    ++total;
    if(ok!=expected || (ok && s.done!=2) || s.now>5000 ||
       (kind==6 && (s.arms || s.calls)) ||
       (path==2 && !expected && (b._lastInteropCopyFenceValue!=1 || b._copyAllocatorFenceValues[0]!=2))) {
        if(++failed<=15) std::printf("FAIL site=%d case=%d done=%llu success=%d elapsed=%llu\n",path,kind,
            (unsigned long long)s.done,int(ok),(unsigned long long)s.now);
    }
}
int main(){
    for(int p=0;p<8;p++){
        for(int kind=0;kind<=10;kind++)check(p,kind);
        for(unsigned i=0;i<10000;i++)check(p, i%7+3, i%19);
    }
    std::printf("DX11 bridge: %u checks, %u failures (four waits, both resize APIs and their queue gates)\n",total,failed);
    return failed!=0;
}
"""
for key, value in pieces.items():
    cpp = cpp.replace('@'+key+'@', value.replace('#pragma once', ''))
if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        source = Path(d) / 'probe.cpp'
        source.write_text(cpp)
        flags = ['-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror']
        if os.getenv('SANITIZE'):
            flags += ['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie']
        subprocess.run(['g++', *flags, str(source), '-o', str(source.with_suffix(''))], check=True)
        subprocess.run([str(source.with_suffix(''))], check=True, timeout=20)
