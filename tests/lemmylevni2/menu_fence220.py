"""Execute the actual menu fence state transitions against deterministic failure injection."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
s = (root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
bridge = (root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
assert bridge.count("if (!MenuOverlayDx::CleanupRenderTarget(!finalImage, _handle))") == 3
logic = s[s.index('static bool MenuRetired220'):s.index('static bool CleanupRenderTargetDx12')]
cleanup = s[s.index('static bool CleanupRenderTargetDx12'):s.index('static void CreateRenderTargetDx11')]
assert cleanup.index('MenuRetired220(g_menuFenceValue, true)') < cleanup.index('SAFE_RELEASE(g_mainRenderTargetResource')
assert s.index('!MenuRetired220(g_allocatorFenceValues[g_menuSlot], false)') < s.index('commandAllocator->Reset()')
assert s.index('currentSCCommandQueue->ExecuteCommandLists(') < s.index('if (!MarkMenu220())')
assert 'g_menuOwner == pSwapChain && MenuOverlayBase::Handle() == hWnd' in s
cpp = r"""
#include <cassert>
#include <cstdio>
#include <cstdint>
using UINT64=uint64_t; using UINT=unsigned; using HANDLE=void*; using DWORD=unsigned; using HRESULT=int;
constexpr DWORD WAIT_FAILED=~0u,WAIT_TIMEOUT=258,WAIT_OBJECT_0=0;
constexpr int S_OK=0, DXGI_ERROR_DEVICE_REMOVED=-1,DXGI_ERROR_WAS_STILL_DRAWING=-2;
#define LOG_ERROR(...) ((void)0)
constexpr unsigned NUM_BACK_BUFFERS=16;
UINT64 now, done, signals, arms, stale, fail, g_menuTimedOut, g_menuFenceValue;
bool g_menuUnmarked=false, badArm=false;
UINT64 g_allocatorFenceValues[NUM_BACK_BUFFERS]{};
unsigned g_menuSlot=0;
UINT64 GetTickCount64(){return now;}
DWORD WaitForSingleObject(HANDLE,DWORD delay){
    if(stale){--stale; ++now;return WAIT_OBJECT_0;}
    now+=delay;return WAIT_TIMEOUT;
}
#include "with_dx12/BridgeFence220.h"
struct Fence{
    UINT64 GetCompletedValue(){return done;}
    int SetEventOnCompletion(UINT64,HANDLE){++arms;return badArm ? -1:0;}
} fence,*g_menuFence=&fence;
HANDLE g_menuFenceEvent=&fence;
struct Queue{
    int Signal(Fence*,UINT64 value){
        ++signals; assert(value==g_menuFenceValue);
        if(fail){--fail;return -1;} return S_OK;
    }
} queue,*currentSCCommandQueue=&queue;
@LOGIC@
int main(){
    for(unsigned i=0;i<100000;++i){
        assert(MenuRetired220(g_allocatorFenceValues[g_menuSlot],false));
        assert(MarkMenu220());
        done=g_menuFenceValue;
    }
    assert(signals==100000 && !arms && !now);
    fail=1; assert(MarkMenu220() && !g_menuUnmarked);
    for(int i=1;i<16;++i) assert(MarkMenu220());
    stale=2;
    for(int i=0;i<31;++i) assert(!MenuRetired220(g_allocatorFenceValues[g_menuSlot],false));
    assert(now==2000 && arms==1);
    done=g_menuFenceValue;
    assert(MenuRetired220(done,false));
    fail=4; assert(!MarkMenu220() && g_menuUnmarked);
    assert(!MenuRetired220(done,false) && !MenuRetired220(g_menuFenceValue,true));
    assert(MenuRetired220(done,false) && !g_menuUnmarked);
    badArm=true;
    assert(!MenuRetired220(g_menuFenceValue,true));
    badArm=false; done=g_menuFenceValue;
    assert(MenuRetired220(g_menuFenceValue,true));
    done=UINT64_MAX;
    assert(!MenuRetired220(0,false) && MenuRetired220(g_menuFenceValue,true));
    puts("PASS menu: 100000 healthy draws, 0 waits, stale signals, 31 attempts/2000 ms total, retry, cleanup and device loss");
}
"""
with tempfile.TemporaryDirectory() as t:
    p = Path(t)
    (p/'test.cpp').write_text(cpp.replace('@LOGIC@',logic))
    subprocess.run(['g++','-std=c++20','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie',
                    '-Wall','-Wextra','-Werror','-O2','-I'+str(root/'OptiScaler'),'test.cpp','-o','test'],cwd=p,check=True)
    subprocess.run([p/'test'],check=True)
