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

# Recycle the real allocator ring and run the actual extra-Present loop. CPU-only
# interfaces inject per-operation failures without sleeping or requiring Windows.
ring = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdint>
using UINT64=uint64_t;
using UINT=unsigned;
using HRESULT=int;
using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0, D3D12_RESOURCE_STATE_COMMON=1,
    D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=2, D3D12_RESOURCE_STATE_PRESENT=3,
    D3D12_RESOURCE_STATE_COPY_SOURCE=4,D3D12_RESOURCE_STATE_COPY_DEST=5,
    WAIT_OBJECT_0=0,S_OK=0;
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(p) (p)
''' + extract(engine, 'static constexpr int  CMD_RING_SLOTS', 'static constexpr UINT MIN_REAL_SWAPCHAIN_BUFFERS') + r'''
enum class Fail { None, Ready, Arm, Timeout, Stale, Removed, RemovedAfterWait, Alloc, List,
                  Close, Signal, Buffer, Resize, Occluded };
static Fail fault;
static unsigned resets,waits,commands,marks,presents,refs;
static uint64_t done,target;
struct LARGE_INTEGER { int64_t QuadPart=1; };
void QueryPerformanceCounter(LARGE_INTEGER*) {}
void hybridWaitUntil(int64_t,double) {}
void* resolveAmdAntiLag2Ext(void* p){return p;}
void markAmdAntiLag2Ext(void*,bool extra){assert(extra);++marks;}
struct ID3D12Resource { void Release(){assert(refs);--refs;} } texture;
struct D3D12_RESOURCE_BARRIER {
    int Type;
    struct { ID3D12Resource* r; int sub,src,dst; } Transition;
};
struct Fence {
    UINT64 GetCompletedValue(){return fault==Fail::Removed ? UINT64_MAX : done;}
    int SetEventOnCompletion(UINT64 n,void*){target=n;return fault==Fail::Arm ? -1:0;}
} fence;
int WaitForSingleObject(void*,int ms) {
    ++waits;
    assert(ms==500 || ms==1000);
    if(fault==Fail::Timeout) return 258;
    if(fault!=Fail::Stale) done=fault==Fail::RemovedAfterWait ? UINT64_MAX : target;
    return WAIT_OBJECT_0;
}
struct Allocator {
    int Reset(){++resets;return fault==Fail::Alloc ? -1:0;}
} allocator;
struct ID3D12CommandList {};
struct ID3D12GraphicsCommandList : ID3D12CommandList {
    int Reset(Allocator*,void*) {return fault==Fail::List ? -1:0;}
    int Close(){return fault==Fail::Close ? -1:0;}
    void ResourceBarrier(int,D3D12_RESOURCE_BARRIER*) {}
    void Release(){}
} list;
struct Device {
    int CreateCommandAllocator(int,Allocator** p){*p=&allocator;return 0;}
    int CreateCommandList(int,int,Allocator*,void*,ID3D12GraphicsCommandList** p){*p=&list;return 0;}
} device;
struct Queue {
    void ExecuteCommandLists(unsigned,ID3D12CommandList**) {++commands;}
    int Signal(Fence*,UINT64 n);
} queue;
struct {
    UINT cmdIdx{},extraLayersAlloc=1;
    UINT64 cmdFenceVal[CMD_RING_SLOTS]{},fenceVal=10;
    Fence* fence=&::fence;
    void* fenceEv=&::fence;
    LARGE_INTEGER qpcFreq{};
    std::atomic<double> maxBlitWaitMs{};
    std::atomic<bool> scShuttingDown{},scResizing{};
    int64_t lastGenLastPresentQpc{};
    std::atomic<int64_t> lastRealFramePresentQpc{};
    Allocator* cmdAlloc[CMD_RING_SLOTS]{};
    ID3D12GraphicsCommandList* cmdList[CMD_RING_SLOTS]{};
    Queue* presentQueue=&queue;
    Device* presentDev=&device;
    ID3D12Resource* extraRing[1][4]{{&texture,&texture,&texture,&texture}};
} g_mfg;
int Queue::Signal(Fence*,UINT64 n) {
    if(fault==Fail::Signal) return -1;
    if(fault==Fail::Resize) g_mfg.scResizing=true;
    done=n;
    return 0;
}
bool ensurePresentFence(){return true;}
void recordCopy(ID3D12GraphicsCommandList*,ID3D12Resource*,ID3D12Resource*) {}
struct Chain {
    unsigned GetCurrentBackBufferIndex(){return 0;}
    int GetBuffer(unsigned,ID3D12Resource** p){
        ++refs; *p=&texture; return fault==Fail::Buffer ? -1:0;
    }
} chain;
''' + extract(engine, 'static bool drainPresentQueueGpu()', 'static void releasePresentGpuResources()') + \
      extract(engine, 'static bool ensurePresentCmd(', 'static HANDLE getThreadHiResTimer()') + \
      extract(engine, '// Copy the generated texture without drawing', '// =============') + r'''
int callOrig(unsigned, unsigned) { ++presents; return fault==Fail::Occluded ? 1:0; }
void present(bool generated) {
    auto* sc=&chain; auto* sc4=sc;
    struct { int extraCnt, ringSlot; bool isGenerated; } ent{4,0,generated};
    constexpr int syncInterval=1,flags=0,subFlags=0;
    if(generated) {
        LARGE_INTEGER c0{},c1{},tG0{};
        double subDtMs=1; int64_t subTicks=1;
''' + extract(engine, '            HRESULT hr = callOrig(0, subFlags);', '            // ZERO sleep in CASE 2:') + r'''
        (void)call0Ms; (void)origLMs;
        return;
    }
''' + extract(engine, '    LARGE_INTEGER r0{}, r1{};', '    if (doDiag && g_mfg.log) {') + r'''
    (void)hr;
}
int main(){
    fault=Fail::Close;
    assert(!ensurePresentCmd(&texture) && !g_mfg.cmdList[0]);
    fault=Fail::None;
    assert(ensurePresentCmd(&texture));
    for(int n=0;n<=int(Fail::Occluded);++n) {
        for(int i=0;i<10000;++i) {
            fault=Fail::None;
            assert(ensurePresentCmd(&texture));
            fault=Fail(n);
            g_mfg.scResizing=false;
            const unsigned slot=g_mfg.cmdIdx%CMD_RING_SLOTS;
            for(auto& f:g_mfg.cmdFenceVal) f=10;
            done=fault==Fail::Ready ? 10:8;
            commands=waits=marks=presents=resets=0;
            present(true);
            const bool ok=n<=int(Fail::Ready);
            assert(!refs && presents==(ok?5u:1u) && marks==(ok?4u:0u));
            assert(commands==(ok?4u:(fault==Fail::Signal || fault==Fail::Resize ? 1u:0u)));
            if(n>=int(Fail::Arm) && n<=int(Fail::RemovedAfterWait)) assert(!resets);
            if(fault==Fail::Ready || fault==Fail::Removed || fault==Fail::Arm) assert(!waits);
            assert(waits<=1);
            if(fault==Fail::Signal) {
                // Queue execution succeeded. No fence was issued, so no allocator reuse until a verified drain.
                auto before=resets;
                g_mfg.cmdIdx=slot;
                uint32_t next=0;
                assert(!beginPresentCmd(next) && resets==before);
                assert(!drainPresentQueueGpu() && g_mfg.cmdFenceVal[slot]==UINT64_MAX);
                fault=Fail::None;
                assert(drainPresentQueueGpu() && !g_mfg.cmdFenceVal[slot]);
            }
            auto before=presents;
            present(false);
            assert(presents==before+1);
        }
    }
    std::puts("PASS AMD Present ring: 140k batches, 12 faults, no unverified allocator reuse or extra Present");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'ring221'
    subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-O1',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-x','c++',
                    '-', '-o',exe],input=ring,text=True,check=True)
    subprocess.run([exe],check=True)
