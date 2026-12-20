"""Exercise the adapted MIT engine, DFG policy, INI and OptiScaler controls without a driver."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(os.environ['AMD22_SRC']).resolve()
src = root / 'src'
cpp = (src / 'wrapper.cpp').read_text(encoding='utf-8')
engine = (src / 'mfg_swapchain.h').read_text(encoding='utf-8')
build = (root / 'scripts/build.ps1').read_text(encoding='utf-8-sig')
for symbol in ('GetAsyncKeyState', 'GetKeyState(', 'VK_HOME', 'MessageBox', 'pollInput(', 'OverlayRenderer',
               'drawOntoBackBuffer(', 'mfg_overlay.h', 'needOverlay', 'MLFG_TEST_HOTSWAP', 'pacingWaitTargetFps('):
    assert symbol not in engine + cpp, symbol
assert 'gen_mfg_overlay' not in build and 'mfg_overlay_shader' not in build
assert 'gen_mfg_pass190.exe' in build and 'recordCopy(cl, bb, srcTex)' in engine
assert 'hybridWaitUntil(targetQ, wMs);' in engine and 'mfg::installAmdPacerHook' in cpp
assert 'int vmode = mfg::VRR_OFF;' in cpp
assert 'LemmyAmdReady22()' in cpp and 'LemmyAmdMultiplier22()' in cpp
assert 'mfg::requested221.store(mfg::pack221(mfg::g_mfg.uiCfg)' in cpp
controls = (src / 'mfg_controls221.h').read_text(encoding='utf-8')
assert 'GetAsyncKeyState' not in controls and 'VK_HOME' not in controls


def extract(data, start, end):
    begin = data.index(start)
    return data[begin:data.index(end, begin)]


program = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <cstdint>
#include <thread>
#include <mutex>
#include <map>
#include <string>
#include "mfg_controls221.h"
#define __declspec(x)
static uint64_t tick=10000;
static uint64_t GetTickCount64() { return tick; }
static std::map<std::string,std::string> values;
static bool WritePrivateProfileStringA(const char*,const char* key,const char* val,const char*) {
    values[key]=val;
    return true;
}
namespace mfg {
struct EngineState {
    std::mutex cfgMtx,iniSaveMtx;
    Settings221 uiCfg{},pendingIniCfg{};
    std::string iniPath="fake";
    std::atomic<bool> iniDirtyAtomic{},fgConfiguredEnabled{true},hotSwapPending{};
    bool iniDirty{},gpuProbeReady{},haveRealTarget{};
    std::atomic<unsigned> atomicSelectedMode{2},desiredRdna2Profile{},desiredNeuralScale{},
                          requestPacerReset{},diagPresentLogsLeft{};
    std::atomic<int> multiplier{2},backendArchGen{4};
    std::atomic<uint64_t> lastRealFramePresentQpc{},lastFgDispatchTick{};
    int vrrMode=VRR_OFF,pendingIniMult{},gpuProbeSamples{},dfgBlockedDownMult{};
    std::atomic<double> activeTargetOutFps{},emaGameBaseDtMs{30};
    uint64_t vrrNextProxyQpc{},iniDirtyAtTick{},dfgUpSinceTick{},dfgDownSinceTick{},dfgLastDownTick{},
             dfgDownBackoffMs{},dfgProbeBackoffMs{},dfgProbeReadySinceTick{},dfgLightSceneSinceTick{},
             dfgLastSwitchTick{},dfgLastStallTick{};
    double dfgProbeFailUtil{},dfgPreProbeUtil{},emaVrrWaitMs{},emaGpuUtil{},emaUncappedRenderMs=30;
    void (*log)(const char*,...) = nullptr;
} g_mfg;
''' + extract(engine, 'static void flushPendingIniSave(bool force', 'static void releaseExtraTextures()') + r'''
void step(int monHz=144) {
    const uint64_t nowTick=tick;
    g_mfg.lastFgDispatchTick.store(tick);
''' + extract(engine, '    // OptiScaler 2.2.1 controls', '    // 4. Track BOTH CPU') + \
    extract(engine, '    // 5. Zero-Jitter Integer Dynamic MFG', '    // 6. Phase-Locked VRR') + r'''
}
} // namespace mfg
''' + extract(cpp, 'extern "C" __declspec(dllexport) unsigned LemmyAmdGet221()', '// End OptiScaler controls') + r'''
using namespace mfg;
unsigned word(unsigned mode,unsigned vrr,unsigned hz,unsigned fps,bool manual=false) {
    return mode|(vrr<<3)|(hz<<5)|(fps<<15)|(unsigned(manual)<<25);
}
int main() {
    auto& s=g_mfg;
    const auto defaults=word(2,0,144,180);
    assert(!LemmyAmdGet221() && !LemmyAmdSet221(defaults));
    requested221.store(pack221(s.uiCfg));
    assert(LemmyAmdGet221()==defaults);
    assert(LemmyAmdSet221(defaults) && !s.iniDirty);
    for(unsigned bit=26;bit<=31;++bit) assert(!LemmyAmdSet221(defaults | (1u<<bit)));
    for(unsigned mode=0;mode<8;++mode) for(unsigned vrr=0;vrr<4;++vrr) for(unsigned n=0;n<1024;++n) {
        bool valid=mode!=1 && mode!=7 && vrr!=3 && n>=40 && n<=600;
        auto input=word(mode,vrr,n,n,true);
        auto old=LemmyAmdGet221();
        assert(LemmyAmdSet221(input)==unsigned(valid));
        assert(LemmyAmdGet221()==(valid?input:old));
    }
    for(unsigned n=0;n<1024;++n) {
        bool hz=n>=40 && n<=600;
        assert(LemmyAmdSet221(word(2,2,n,180))==unsigned(hz));
        assert(LemmyAmdSet221(word(0,0,144,n,true))==unsigned(hz));
    }
    assert(LemmyAmdSet221(0) && LemmyAmdGet221()==word(0,0,144,180));
    assert(LemmyAmdSet221(word(6,0,0,0)) && s.multiplier==2 && s.requestPacerReset==0);
    step();
    assert(s.multiplier==6 && s.requestPacerReset==1 && s.activeTargetOutFps==0);
    s.requestPacerReset=0;
    tick+=349;
    step();
    assert(!s.requestPacerReset && values.empty());
    ++tick;
    step();
    assert(values["FrameGenMode"]=="6" && values["AutoVrrCap"]=="2");
    assert(values["DfgAuto"]=="1" && values["ManualVrrHz"]=="144" && values["DfgTargetFps"]=="180");
    assert(LemmyAmdSet221(word(3,1,120,144)));
    step(165);
    assert(s.multiplier==3 && std::abs(s.activeTargetOutFps-165*.965)<1e-6);
    assert(LemmyAmdSet221(word(2,2,120,144)));
    step();
    assert(s.multiplier==2 && std::abs(s.activeTargetOutFps-120*.965)<1e-6);
    flushPendingIniSave(true);
    assert(values["AutoVrrCap"]=="0" && values["ManualVrrHz"]=="120");
    assert(LemmyAmdSet221(word(0,0,120,180)));
    step(240);
    assert(s.multiplier==2 && s.activeTargetOutFps==0);
    tick+=849; step(240); assert(s.multiplier==2);
    tick+=1; step(240); assert(s.multiplier==6 && s.atomicSelectedMode==0);
    assert(LemmyAmdSet221(word(0,0,120,100,true)));
    step(); assert(s.activeTargetOutFps==100);
    tick+=2500; step(); assert(s.multiplier==5);
    assert(LemmyAmdSet221(word(2,0,120,180)));
    step(); assert(s.multiplier==2 && s.activeTargetOutFps==0);
    // Getter and Present can race a UI update but must never see mixed fields.
    const unsigned a=word(3,2,85,560), b=word(6,0,555,88,true);
    assert(LemmyAmdSet221(a));
    std::atomic<bool> start{false};
    std::thread writer([&]{
        while(!start.load()) std::this_thread::yield();
        for(unsigned n=0;n<200000;++n) assert(LemmyAmdSet221(n%2 ? a:b));
    });
    start.store(true);
    for(unsigned n=0;n<200000;++n) {
        auto status=LemmyAmdGet221();
        assert(status==a || status==b);
        step();
        auto applied=pack221(s.uiCfg);
        assert(applied==a || applied==b);
    }
    writer.join();
    step();
    assert(pack221(s.uiCfg)==a);
    // A request just before shutdown survives even without another Present.
    assert(LemmyAmdSet221(word(0,1,111,201,true)));
    flushPendingIniSave(true);
    assert(values["FrameGenMode"]=="DFG" && values["AutoVrrCap"]=="1");
    assert(values["DfgAuto"]=="0" && values["DfgTargetFps"]=="201");
    std::puts("PASS 2.2.1 controls, DFG, single limiter, INI, 200k concurrent updates");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'provider221'
    subprocess.run(['g++','-std=c++17','-I',src,'-pthread','-Wall','-Wextra','-Werror','-O1',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-x','c++',
                    '-', '-o',exe],input=program,text=True,check=True)
    subprocess.run([exe],check=True)
