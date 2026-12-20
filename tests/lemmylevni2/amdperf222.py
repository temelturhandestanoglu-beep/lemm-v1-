"""Trace the *actual* adapted real Present path. CPU mock, no device or Windows needed."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = Path(os.environ['AMD22_SRC']) / 'src'
present = (src / 'mfg_swapchain.h').read_text(encoding='utf-8-sig')
wrapper = (src / 'wrapper.cpp').read_text(encoding='utf-8-sig')
host = (root / 'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp').read_text(encoding='utf-8-sig')
binding = (root / 'OptiScaler/dlssnr/AmdMfg22.inl').read_text(encoding='utf-8-sig')
assert 'LemmyAmdRead222(' in wrapper, '2.2.1 only reports submitted batches'
assert present.count('stats222.dispatch(') == 3
assert wrapper.count('stats222.dispatch(') == 2
assert 'stats222.proxy(hr, p0.QuadPart, p1.QuadPart)' in present
assert 'LemmyAmdRead222' in binding and 'LemmyAMD222' in binding
assert 'Poll222(_amd22' in host


def section(code, first, last):
    i = code.index(first)
    return code[i:code.index(last, i)]


program = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <mutex>
#include <thread>
#include "mfg_stats222.h"
#include "AmdMfgStats222.h"
#define __declspec(x)
#define SUCCEEDED(x) ((x) >= 0)
#define FAILED(x) ((x) < 0)
#define IID_PPV_ARGS(p) (p)
using HRESULT=int;
using UINT=unsigned;
constexpr int DXGI_PRESENT_TEST=1, DXGI_PRESENT_ALLOW_TEARING=512, S_OK=0,
              D3D12_RESOURCE_STATE_COMMON=0, MAX_EXTRA_FRAMES=4, RING_SLOTS=6;
struct LARGE_INTEGER { int64_t QuadPart=1; };
void QueryPerformanceCounter(LARGE_INTEGER* t) { static int64_t q=1; t->QuadPart=++q; }
unsigned GetTickCount64() {return 100;}
struct DXGI_PRESENT_PARAMETERS {} params;
struct ID3D12Resource { void Release(){} } texture;
struct IDXGISwapChain {
    UINT GetCurrentBackBufferIndex(){return 0;}
    HRESULT GetBuffer(UINT,ID3D12Resource** out) { *out=&texture; return 0; }
} chain,other;
using IDXGISwapChain1=IDXGISwapChain;
using IDXGISwapChain4=IDXGISwapChain;
int sequence,failAt,answer;
HRESULT send(IDXGISwapChain*,UINT,UINT) { return ++sequence==failAt ? answer : 0; }
HRESULT send1(IDXGISwapChain* s,UINT a,UINT b,const DXGI_PRESENT_PARAMETERS*){ return send(s,a,b); }
bool allowCopy=true,canBegin=true;
bool ensurePresentCmd(ID3D12Resource*){return canBegin;}
bool submitSubFrameBlitAsync(ID3D12Resource*,ID3D12Resource*,int){ return allowCopy; }
void hybridWaitUntil(int64_t,double){}
void* resolveAmdAntiLag2Ext(void*){return nullptr;}
void markAmdAntiLag2Ext(void*,bool){assert(false);}
namespace mfg {
''' + section(present, 'struct PresentQueueEntry {', 'struct EngineState {') + r'''
struct Engine {
    std::atomic<uint64_t> totalRealPresents{},totalMfgBursts{},unmatchedReal221{},
        lastFgDispatchTick{},amdStepTicks{},amdBaseTicks{},amdDelay1Ticks{},lastRealFramePresentQpc{};
    std::atomic<int> atomicSelectedMode{},diagPresentLogsLeft{},activeRealPresents{},multiplier{2};
    std::atomic<bool> fgConfiguredEnabled{},scShuttingDown{},scResizing{};
    std::atomic<double> liveGpuUtilPct{},emaGameBaseDtMs{},liveBaseFps{},liveOutFps{};
    bool haveRealTarget=false,pacerHookActive=false,presentQueue=true;
    int64_t lastOutPresentQpc=0,lastRealPresentQpc=0,lastGenLastPresentQpc=0;
    LARGE_INTEGER qpcFreq{1000000};
    IDXGISwapChain* realSC=&chain;
    decltype(&send) origPresent=send;
    decltype(&send1) origPresent1=send1;
    LogFn log=nullptr;
    std::deque<PresentQueueEntry> presentQueueFifo;
    std::mutex queueMtx;
    ID3D12Resource* extraRing[1][4]{{&texture,&texture,&texture,&texture}};
    struct {
        void recordOutputPresent(bool,int,int,float){}
        std::atomic<unsigned> liveVramUsedMB{},liveVramBudgetMB{};
        struct { std::atomic<double> liveMlfgGpuMs{}; } gpuTs;
    } tele;
} g_mfg;
''' + section(present,'static HRESULT handleRealPresent(', 'static HRESULT STDMETHODCALLTYPE hook_RealPresent(') + r'''
}
using namespace LemmyAmd22;
using namespace mfg;
bool ready=false;
unsigned LemmyAmdGet221(){ return ready ? 2:0; }
''' + wrapper[wrapper.index('extern "C" __declspec(dllexport) unsigned LemmyAmdRead222('):] + r'''
Counts222 snapshot(){
    Counts222 c{};
    assert(LemmyAmdRead222(c.data(),c.size())==Count222);
    return c;
}
int main(){
    uint64_t out[Count222]={42};
    assert(!LemmyAmdRead222(out,Count222) && out[0]==42);
    ready=true;
    assert(!LemmyAmdRead222(nullptr,Count222));
    assert(!LemmyAmdRead222(out,Count222-1) && out[0]==42);
    assert(!LemmyAmdRead222(out,Count222+1) && out[0]==42);
    Window222 window;
    Report222 report;
    assert(!window.Poll(LemmyAmdRead222,1000,Sample222::Start,report));
    assert(!window.Poll(LemmyAmdRead222,5999,Sample222::Periodic,report));
    assert(snapshot()==Counts222{});
    handleRealPresent(&other,0,0,nullptr);
    handleRealPresent(&chain,0,DXGI_PRESENT_TEST,nullptr);
    g_mfg.scResizing=true;
    handleRealPresent(&chain,0,0,nullptr);
    g_mfg.scResizing=false;
    g_mfg.scShuttingDown=true;
    handleRealPresent(&chain,0,0,nullptr);
    g_mfg.scShuttingDown=false;
    assert(snapshot()==Counts222{});
    for (int n=0;n<1000;++n){
        stats222.dispatch(6,6,0);
        stats222.proxy(0,1,31);
        g_mfg.presentQueueFifo.push_back({true,6,0,4});
        g_mfg.presentQueueFifo.push_back({false,6,-1,0});
        assert(handleRealPresent(&chain,0,0,&params)==0);
        assert(handleRealPresent(&chain,0,0,nullptr)==0);
    }
    assert(window.Poll(LemmyAmdRead222,6000,Sample222::Periodic,report));
    assert(report.elapsedMs==5000 && report.Originals()==1000 && report.Generated()==5000);
    assert(report.Rate(report.Originals())==200 && report.Rate(report.Generated()+report.Originals())==1200);
    assert(report.ProxyMs(10000)==3 && report.ProxyMs(0)==0 && report.delta[ProxyOk]==1000);
    assert(report.delta[RequestedGen]==5000 && report.delta[QueuedGen]==5000);
    assert(report.delta[FirstOk]==1000 && report.delta[ExtraOk]==4000 && report.delta[Skipped]==0);
    assert(!window.Poll(LemmyAmdRead222,6001,Sample222::Periodic,report));
    // Positive DXGI statuses including occlusion must never count towards output.
    // A failing extra present stops the burst and accounts for remaining skipped frames.
    Counts222 expected=snapshot();
    for(int i=0;i<120000;++i){
        int mult=2+i%5;
        int fault=(i/5)%8;
        bool generated=fault!=7;
        const int planned=generated?mult-1:1;
        failAt=0; sequence=0;
        allowCopy=fault!=3; canBegin=fault!=4;
        if(fault==1 || fault==2 || fault==5 || fault==7){
            failAt=1+(i/40)%planned;
            answer=fault==1 ? 0x087a0001 : fault==2 ? 1 : -1;
        }
        int calls=failAt ? failAt : (allowCopy && canBegin ? planned : 1);
        int ok=calls-(failAt!=0);
        if(failAt) ++expected[answer<0 ? Failed : answer==1 ? OtherStatus : Occluded];
        if(generated){
            ++expected[Groups];
            expected[RequestedGen]+=5;
            expected[QueuedGen]+=mult-1;
            stats222.dispatch(6,mult,0);
            expected[FirstOk]+=(ok>0);
            expected[ExtraOk]+=std::max(ok-1,0);
            expected[Skipped]+=planned-calls;
        }
        g_mfg.presentQueueFifo.push_back({generated,mult,0,generated?mult-2:0});
        assert(handleRealPresent(&chain,1,0,i%2?&params:nullptr)==(failAt ? answer : 0));
        assert(sequence==calls);
        stats222.proxy(-1,9,8);
        ++expected[ProxyNotOk];
        assert(snapshot()==expected);
    }
    stats222.dispatch(6,6,1);
    failAt=0;
    handleRealPresent(&chain,0,0,nullptr); // early, unlabelled real
    g_mfg.presentQueueFifo.push_back({false,1,-1,0});
    handleRealPresent(&chain,0,0,&params);
    assert(window.Poll(LemmyAmdRead222,7000,Sample222::End,report));
    assert(report.delta[DispatchFailed]==1 && report.delta[SingleOk]==2 && report.Originals()==2);
    assert(report.delta[RequestedGen]==105001*5 && report.delta[ProxyTimed]==0);
    assert(!window.Poll(LemmyAmdRead222,7100,Sample222::Start,report));
    // Snapshots never split a multi-counter dispatch even with two concurrent writers.
    auto base=snapshot();
    auto add=[](){for(int i=0;i<100000;++i) stats222.dispatch(6,3,0);};
    std::thread writer1(add),writer2(add);
    for(int n=0;n<100000;++n){
        Counts222 c{};
        if(!LemmyAmdRead222(c.data(),Count222)) continue;
        assert(c[RequestedGen]-base[RequestedGen]==5*(c[Groups]-base[Groups]));
        assert(c[QueuedGen]-base[QueuedGen]==2*(c[Groups]-base[Groups]));
    }
    writer1.join();writer2.join();
    assert(window.Poll(LemmyAmdRead222,12100,Sample222::Periodic,report));
    assert(report.delta[Groups]==200000 && report.delta[RequestedGen]==1000000 && report.delta[QueuedGen]==400000);
    assert(report.Generated()==0 && report.Originals()==0);
    std::puts("PASS AMD 2.2.2: 121k real DXGI branches with mocks, 200k concurrent dispatches, windows and ABI");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'amd222'
    subprocess.run(['g++','-std=c++17','-I',src,'-I',root/'OptiScaler/dlssnr','-pthread',
                    '-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-no-pie','-x','c++','-','-o',exe],
                   input=program,text=True,check=True)
    subprocess.run([exe],check=True)
