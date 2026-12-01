#!/usr/bin/env python3
"""1.1.6 G4: the STALL line names the presenting thread's phase and the D3D11 bridge state.

(1) Production HostProgress scopes (LMV_HOST_PROGRESS_TEST) publish the in-process phase: a present thread held 7 s
inside CoreVisiblePresent is reported as phase=CoreVisiblePresent phaseAge=7.0 by a separate watchdog thread; nested
scopes restore their parent, CoreGuide sub-scopes keep the phase, other threads never write, and the x86 journal
written through writerView is unchanged.
(2) The production _CopyDx11BackBufferToShared and _BridgeFailure (extracted, run against the bridge_copy_162 fakes)
record why the D3D11 copy failed and print it as step=D3D11 copy (<reason>); the STALL suffix carries
bridgeFallbacks / lastBridgeStep / copyPoisoned.
(3) Source: both STALL lines append the suffix, Stall::Present binds the presenting thread."""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp'

PHASE = r'''#define LMV_HOST_PROGRESS_TEST
#include "diagnostics/StallPhase116.h"
#include <cassert>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
namespace P = Lemmylevni::Diagnostics::HostProgress;
using Lemmylevni::Diagnostics::StallPhase::Suffix;
std::mutex m; std::condition_variable cv; int step = 0; std::string seen;
int main(){
    P::testThread = 5; P::testNow = 1000;
    // Not bound yet: scopes publish nothing.
    P::Call(P::Phase::CoreVisiblePresent, []{ return 0; });
    assert(Suffix(P::testNow) == " phase=Idle phaseAge=n/a thread=0");
    P::BindLocalThread();
    // The x86 journal keeps working exactly as before.
    P::Shared shared; P::Initialize(shared, 41, 77); shared.hostPid.store(42); shared.writerThread.store(5);
    P::BindForTest(&shared, 42, 5);
    assert(P::BeginFrame(77, 2, 3, 4, 5, 1, 1075));
    std::thread watchdog([]{
        std::unique_lock lock(m);
        cv.wait(lock, []{ return step == 1; });
        seen = Suffix(P::testNow);          // read from another thread while the present thread is held
        step = 2; cv.notify_all();
    });
    P::Call(P::Phase::CorePrepare, [&]{
        P::testNow = 1500;
        return P::Call(P::Phase::CoreVisiblePresent, [&]{
            P::Snapshot journal; assert(P::Read(shared, journal) && journal.phase == P::Phase::CoreVisiblePresent);
            std::unique_lock lock(m);
            P::testNow = 8500;                  // 7 s inside the game's visible Present
            step = 1; cv.notify_all();
            cv.wait(lock, []{ return step == 2; });
            return 0;
        });
        assert(Suffix(P::testNow) == " phase=CorePrepare phaseAge=7.5 thread=5");
        // A CoreGuide sub-scope keeps the phase it runs in.
        P::Call(P::Phase::CoreGuides, [&]{
            P::Call(P::CoreGuideDetail::RenderFinalization, [&]{
                assert(Suffix(P::testNow).starts_with(" phase=CoreGuides phaseAge=0.0 ")); return 0; });
            return 0; });
        return 0;
    });
    watchdog.join();
    std::printf("STALL%s\n", seen.c_str());
    assert(seen == " phase=CoreVisiblePresent phaseAge=7.0 thread=5");
    assert(Suffix(P::testNow) == " phase=Idle phaseAge=n/a thread=5");
    P::Snapshot journal; assert(P::Read(shared, journal) && journal.phase == P::Phase::HostFrame);
    // Another thread (an NR worker) never writes the presenting thread's phase.
    P::testThread = 9;
    P::Call(P::Phase::NrPrepare, [&]{ assert(Suffix(P::testNow).starts_with(" phase=Idle ")); return 0; });
    P::testThread = 5;
    std::puts("PASS phase");
}
'''


def block(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def copy_unit():
    source = BRIDGE.read_text()
    base = (ROOT / 'tests/bridge_copy_162.cpp.in').read_text()
    base = base[:base.index('void require(')]
    def rep(old, new):
        nonlocal base
        assert base.count(old) == 1, old
        base = base.replace(old, new)
    rep('#include "diagnostics/BridgeStall116.h" // 1.1.6 G4: copy failure reasons\n',
        '#include "diagnostics/BridgeStall116.h" // 1.1.6 G4: copy failure reasons\n#include <climits>\n#include <format>\n')
    rep('#define LOG_ERROR(...) ((void)0)\n#define LOG_WARN(...) ((void)0)\n',
        'static std::vector<std::string> logs;\n#define LOG_ERROR(...) logs.push_back(std::format(__VA_ARGS__))\n'
        '#define LOG_WARN(...) logs.push_back(std::format(__VA_ARGS__))\n'
        'constexpr HRESULT S_OK=0,DXGI_ERROR_WAS_STILL_DRAWING=-2;constexpr UINT DXGI_PRESENT_DO_NOT_WAIT=8;\n'
        'struct Device{HRESULT reason=0;HRESULT GetDeviceRemovedReason(){return reason;}};\n')
    rep('struct Swap{Resource buffer;UINT GetCurrentBackBufferIndex(){return 0;}HRESULT GetBuffer(UINT,Resource** p){*p=&buffer;return 0;}};',
        'struct Swap{Resource buffer;HRESULT getBuffer=0;UINT GetCurrentBackBufferIndex(){return 0;}'
        'HRESULT GetBuffer(UINT,Resource** p){*p=getBuffer<0?nullptr:&buffer;return getBuffer;}HRESULT Present(UINT,UINT){return 0;}};')
    rep('struct Dx11wDx12SC{\n',
        'struct Dx11wDx12SC{\n Device* _dx11Device=nullptr;Device* _dx12Device=nullptr;UINT _presentFallbacks=0;'
        'bool _ResizeFgToReal(){return false;}HRESULT _BridgeFailure(UINT,UINT,const char*);\n')
    methods = block(source, 'bool Dx11wDx12SC::_CopyDx11BackBufferToShared(') + '\n' + \
        block(source, 'bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer(') + '\n' + \
        block(source, 'HRESULT Dx11wDx12SC::_BridgeFailure(')
    if 'bool Dx11wDx12SC::_WaitForCopyAllocator(' in source:
        methods += '\n' + block(source, 'bool Dx11wDx12SC::_WaitForCopyAllocator(')
    return base.replace('// METHODS', methods) + r'''
namespace BS = Lemmylevni::BridgeStall;
void require(bool b,const char* m){if(!b)throw std::runtime_error(m);}
std::string Fail(Dx11wDx12SC& sc,const char* step){
    logs.clear();sc._bridgeRecovery.Succeeded();sc._BridgeFailure(0,0,step);
    return logs.empty()?std::string():logs.back();
}
int main(){try{
 Dx11wDx12SC sc;Resource sources[3];Allocator allocators[3];List lists[3];Queue queue;Fence fence;Swap visible,real;Context context;Device d11,d12;
 for(unsigned i=0;i<3;++i){sources[i].id=(i+1)*11;sc._openedDx11BackBuffers.push_back(&sources[i]);sc._sharedDx11BackBufferCopies.push_back(&sources[i]);sc._copyAllocators.push_back(&allocators[i]);sc._copyCommandLists.push_back(&lists[i]);}
 sc._openedDx11BackBufferStates={0,0,0};sc._copyAllocatorFenceValues={9,3,8};sc._sourceReadFenceValues={0,0,0};
 sc._dx12CommandQueue=&queue;sc._copyFence=&fence;sc._fgSwapChain=&visible;sc._real=&real;sc._dx11Context=&context;sc._dx11Device=&d11;sc._dx12Device=&d12;fence.completed=3;
 require(BS::Suffix().empty(),"no bridge, no bridge suffix");
 BS::BridgeCreated();
 // D3D12 still reads the source and the wait budget runs out.
 require(sc._CopyDx11SharedToDx12FGBackBuffer(2),"setup submission");
 now=100;require(!sc._CopyDx11BackBufferToShared(0)&&BS::copyFailure==BS::CopyFailure::SourceBusy,"busy source reason");
 auto line=Fail(sc,"D3D11 copy");std::cout<<line<<'\n';
 require(line=="Dx11wDx12SC: step=D3D11 copy (SourceBusy) failed (1 consecutive); visible frame deferred, NR retained","copy reason in the log line");
 require(BS::Suffix()==" bridgeFallbacks=1 lastBridgeStep=D3D11 copy (SourceBusy) copyPoisoned=0","STALL bridge suffix");
 // Other reasons.
 sc._currentFakeIndex=7;require(!sc._CopyDx11BackBufferToShared(0)&&BS::copyFailure==BS::CopyFailure::NoSharedCopy,"no shared copy");
 sc._currentFakeIndex=0;sc._dx11Context=nullptr;require(!sc._CopyDx11BackBufferToShared(0)&&BS::copyFailure==BS::CopyFailure::NoDevice,"no device");
 sc._dx11Context=&context;fence.completed=10;real.getBuffer=-5;
 require(!sc._CopyDx11BackBufferToShared(0)&&BS::copyFailure==BS::CopyFailure::GetBuffer,"GetBuffer");
 require(Fail(sc,"D3D11 copy")=="Dx11wDx12SC: step=D3D11 copy (GetBuffer) failed (2 consecutive); visible frame deferred, NR retained","GetBuffer in log");
 real.getBuffer=0;require(sc._CopyDx11BackBufferToShared(0),"healthy copy");
 queue.signalResult=-1;require(!sc._CopyDx11SharedToDx12FGBackBuffer(0)&&sc._copyTimeline.Poisoned(),"poison");
 require(!sc._CopyDx11BackBufferToShared(0)&&BS::copyFailure==BS::CopyFailure::CopyPoisoned,"poisoned reason");
 Fail(sc,"D3D11 copy");
 require(BS::Suffix()==" bridgeFallbacks=3 lastBridgeStep=D3D11 copy (CopyPoisoned) copyPoisoned=1","poisoned suffix");
 // Any other step is reported as is.
 require(Fail(sc,"FG Present")=="Dx11wDx12SC: step=FG Present failed (4 consecutive); visible frame deferred, NR retained","other step");
 BS::Succeeded(false);require(BS::Suffix()==" bridgeFallbacks=0 lastBridgeStep=FG Present copyPoisoned=0","success resets fallbacks");
 BS::BridgeDestroyed();require(BS::Suffix().empty(),"bridge gone");
 std::cout<<"PASS copy reasons\n";
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''


def source_test():
    stall = (ROOT / 'OptiScaler/menu/LemmylevniStall.h').read_text()
    assert stall.count('const auto where = Diagnostics::StallPhase::Suffix(Diagnostics::HostProgress::Now());') == 1
    assert stall.count('game window in front: {}){}",') == 1
    assert stall.count('(state snapshot unavailable){}",') == 1
    assert stall.count(', where);') == 2
    assert 'Diagnostics::HostProgress::BindLocalThread();' in block(stall, 'inline void Present(double now)')
    bridge = BRIDGE.read_text()
    copy = block(bridge, 'bool Dx11wDx12SC::_CopyDx11BackBufferToShared(')
    assert 'return false' not in copy
    for reason in ('NoSharedCopy', 'NoDevice', 'CopyPoisoned', 'SourceBusy', 'GetBuffer'):
        assert 'CopyFailure::' + reason in copy, reason
    assert 'Lemmylevni::BridgeStall::BridgeCreated();' in block(bridge, 'Dx11wDx12SC::Dx11wDx12SC(')
    assert 'Lemmylevni::BridgeStall::BridgeDestroyed();' in block(bridge, 'Dx11wDx12SC::~Dx11wDx12SC()')
    print('PASS source', flush=True)


def build_and_run(source, name, out, extra=()):
    cpp, exe = out / (name + '.cpp'), out / name
    cpp.write_text(source)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
                    '-I' + str(ROOT / 'OptiScaler'), *extra, str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=60, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source_test()
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        build_and_run(PHASE, 'phase', out)
        build_and_run(copy_unit(), 'copy', out)
    print('PASS test_stall_phase116')


if __name__ == '__main__':
    sys.exit(main())
