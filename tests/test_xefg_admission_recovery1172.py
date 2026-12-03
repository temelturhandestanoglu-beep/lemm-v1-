#!/usr/bin/env python3
"""1.1.7.2: XeMFG after a failed SetEnabled on the admission path, from the production source.

SetSdkEnabled, SuppressAdmission, RearmAdmission (and, when present,
NoteAdmissionFailure / TryRecoverAdmission) are extracted unchanged from
OptiScaler/framegen/xefg/XeFG_Dx12.cpp and driven frame by frame against a scripted
SDK SetEnabled. CPU only: no XeFG runtime, swapchain or GPU is executed.

--mode red runs the 1.1.7.1 source (--source) and must reproduce exactly REQUIRED_RED.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_RED = {
    'one transient SetEnabled failure no longer ends XeMFG for the session',
    'recovery after a failed rearm (guides back)',
}


def function(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


HARNESS = r'''
#include "tests/host_progress_boundary_stub.h"
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include "OptiScaler/framegen/xefg/XeFGAdmissionRecovery.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <vector>
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_INFO(...) ((void)0)
constexpr unsigned BUFFER_COUNT=4;
using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3,
              XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9;
enum class FGInput { Upscaler, ForceXeLL };
struct State { FGInput activeFgInput=FGInput::Upscaler; bool isShuttingDown=false, fgChanged=false;
               static State& Instance(){ static State s; return s; } };
namespace Lemmylevni::Measure { enum class Counter { XefgAdmissionFailed, XefgAdmissionRecovered }; inline void Count(Counter){} }
std::deque<int> script;           // SDK results to return, then success
unsigned sdkCalls=0; bool lastEnable=false, uncertain=false, enabledWhileUncertain=false;
namespace XeFGProxy {
    int Set(void*, unsigned enabled){
        ++sdkCalls; lastEnable=enabled; if(enabled && uncertain) enabledWhileUncertain=true;
        int r=0; if(!script.empty()){ r=script.front(); script.pop_front(); }
        if(r!=0) uncertain=true; else if(!enabled) uncertain=false;
        return r; }
    auto SetEnabled(){ return &Set; }
}
struct XeFG_Dx12 {
    struct Slot { struct Key { std::uint64_t sourceSerial=0; } key; };
    enum class SdkGeneration { Off, On, LatencyOnly, Uncertain };
    std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::On};
    bool _generationOff=false,_presentPrepared=false,_admissionFailed=false,_interpolationFailed=false,
         _admissionSuppressed=false,_admissionRejected=false,_isActive=true,_waitingNewFrameData=false;
    xefg::AdmissionRecovery::Tracker _admissionRecovery;
    std::atomic<std::uint64_t> _sdkContextGeneration{1};
    std::atomic<unsigned> _lastPresentedFrames{0};
    void* _swapChainContext=reinterpret_cast<void*>(1);
    std::uint64_t _probeCompleteSerial=0,_suppressedThrough=0,_frameCount=100;
    std::array<Slot,BUFFER_COUNT> _admissionSlots{};
    std::array<std::vector<int>,BUFFER_COUNT> _resourceReady{};
    std::array<bool,BUFFER_COUNT> _noUi{},_noHudless{};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess;
    std::atomic<bool> _destroyCallInProgress{false}; bool _swapchainDestroyUncertain=false;
    unsigned targets=0; void UpdateTarget(){ ++targets; }
    xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    bool SuppressAdmission(); bool RearmAdmission();
    void NoteAdmissionFailure(int result, const char* where);
    bool TryRecoverAdmission();
    // The ordinary FG-change path: pause, then Activate (SetEnabled(true)) when not blocked.
    void EvaluateChange(){
        auto& s=State::Instance();
        if(!s.fgChanged) return;
        if(_interpolationFailed) return;            // Activate refuses after an SDK failure
        if(_sdkGeneration==SdkGeneration::Uncertain) return;
        s.fgChanged=false;
        if(!_isActive && SetSdkEnabled(true)==XEFG_SWAPCHAIN_RESULT_SUCCESS){ _isActive=true; _generationOff=false; }
    }
};
@FUNCTIONS@
@FALLBACK@
static int failures=0;
static void Check(bool ok,const char* name){ std::printf("%s %s\n", ok?"PASS":"FAIL", name); if(!ok) ++failures; }
static bool Generating(const XeFG_Dx12& x){ return x._isActive && !x._admissionFailed && !x._interpolationFailed &&
    x._sdkGeneration==XeFG_Dx12::SdkGeneration::On; }
// One Present: a frame without guides suppresses admission; a frame with guides probes, then rearms.
static void Frame(XeFG_Dx12& x, bool guides){
    ++x._frameCount;
    x.TryRecoverAdmission();
    x.EvaluateChange();
    if(!x._isActive) return;
    if(!guides){ x.SuppressAdmission(); return; }
    if(x._admissionSuppressed){
        if(!x._probeCompleteSerial){ x._probeCompleteSerial=x._frameCount; return; }
        if(x._frameCount>x._probeCompleteSerial) x.RearmAdmission();
    }
}
static XeFG_Dx12* Fresh(){ State::Instance()=State{}; script.clear(); sdkCalls=0; uncertain=enabledWhileUncertain=false; return new XeFG_Dx12(); }
int main(){
    {   auto* x=Fresh(); script={-17};             // HRESULT failure on the Off of one frame without guides
        Frame(*x,false); bool failed=x->_admissionFailed;
        for(int i=0;i<1000;++i) Frame(*x,true);
        Check(failed && Generating(*x), "one transient SetEnabled failure no longer ends XeMFG for the session"); delete x; }
    {   auto* x=Fresh();
        Frame(*x,false); for(int i=0;i<3;++i) Frame(*x,true);
        Check(Generating(*x) && x->_admissionRecovery.attempts==0, "a frame without guides still recovers by probe and rearm"); delete x; }
    {   auto* x=Fresh(); Frame(*x,false); Frame(*x,true); script={-18};   // the rearm fails
        for(int i=0;i<1000;++i) Frame(*x,true);
        Check(Generating(*x), "recovery after a failed rearm (guides back)"); delete x; }
    {   auto* x=Fresh(); script={-6};              // device error: not cured by Off/On
        Frame(*x,false); for(int i=0;i<1000;++i) Frame(*x,true);
        Check(x->_admissionFailed && !Generating(*x) && sdkCalls==1, "a device error is not retried"); delete x; }
    {   auto* x=Fresh(); script.assign(1000,-17);  // the SDK never accepts again
        Frame(*x,false); unsigned before=sdkCalls; for(int i=0;i<20000;++i) Frame(*x,true);
        Check(x->_admissionFailed && sdkCalls-before<=8, "retries are bounded (at most 8 per swapchain)"); delete x; }
    {   auto* x=Fresh(); x->_interpolationFailed=true;   // SetNumInterpolatedFrames failed (needs a new swapchain)
        Frame(*x,true); script={-17}; Frame(*x,false); for(int i=0;i<1000;++i) Frame(*x,true);
        Check(x->_admissionFailed && !Generating(*x), "a failed count change still waits for a new swapchain"); delete x; }
    {   auto* x=Fresh(); script={-17,-17}; Frame(*x,false);
        for(int i=0;i<2000;++i) Frame(*x,true);
        Check(!enabledWhileUncertain, "never re-enables from the uncertain state (acknowledged Off first)"); delete x; }
    return failures?1:0;
}
'''

FALLBACK = r'''
void XeFG_Dx12::NoteAdmissionFailure(int, const char*) {}
bool XeFG_Dx12::TryRecoverAdmission() { return false; }
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--mode', choices=('red', 'green'), required=True)
    p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp')
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    src = a.source.read_text()
    names = ['xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(', 'bool XeFG_Dx12::SuppressAdmission(',
             'bool XeFG_Dx12::RearmAdmission(']
    recovery = 'bool XeFG_Dx12::TryRecoverAdmission(' in src
    if recovery:
        names += ['void XeFG_Dx12::NoteAdmissionFailure(', 'bool XeFG_Dx12::TryRecoverAdmission(']
    functions = '\n'.join(function(src, n) for n in names)
    functions = functions.replace('magic_enum::enum_name(result)', 'result')
    cpp = HARNESS.replace('@FUNCTIONS@', functions).replace('@FALLBACK@', '' if recovery else FALLBACK)
    path = a.out / f'xefg_recovery_{a.mode}.cpp'
    path.write_text(cpp)
    binary = a.out / f'xefg_recovery_{a.mode}'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wno-unused-parameter', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-pthread', '-I', str(ROOT), '-I', str(ROOT / 'OptiScaler'), str(path),
                    '-o', str(binary)], check=True)
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    print(run.stdout + run.stderr)
    failed = {line[5:] for line in run.stdout.splitlines() if line.startswith('FAIL ')}
    (a.out / f'{a.mode}.json').write_text(json.dumps({'mode': a.mode, 'source': str(a.source), 'exit': run.returncode,
                                                      'failed': sorted(failed), 'gpu_executed': False}, indent=2) + '\n')
    if a.mode == 'green':
        return run.returncode
    if failed != REQUIRED_RED:
        print('RED mismatch: expected exactly', sorted(REQUIRED_RED), 'got', sorted(failed))
        return 1
    print('RED reproduced')
    return 0


if __name__ == '__main__':
    sys.exit(main())
