"""Run production bridge waits, transition ownership and fence checks with deterministic D3D12 doubles."""
from pathlib import Path
import subprocess
import tempfile
import sys
from run import CXX, cut

root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]) / "OptiScaler"
bridge = (root / "with_dx12/dx11_with_dx12_sc.cpp").read_text(encoding="utf-8-sig")
hooks = (root / "hooks/FG_Hooks.cpp").read_text(encoding="utf-8-sig")
wrapped = (root / "wrapped/wrapped_swapchain.cpp").read_text(encoding="utf-8-sig")
# Check both resize entry points and the ordering around the operations that
# cannot be rolled back. Runtime cases below exercise the actual helpers.
if (root / "hooks/FgQueues22.h").exists():
    assert "FgQueues22::Observe(hWnd, pDevice);" in wrapped
    assert hooks.count("capture.Publish(")==2
    assert "WaitForQueueIdle(" not in hooks
    assert hooks.index("FgQueues22::Defer(This)") < hooks.index("FgQueues22::Forget(This)")
    for start, end in [("::ResizeBuffers(", "::ResizeTarget("), ("::ResizeBuffers1(", "::SetHDRMetaData(")]:
        fn = cut(bridge, "Dx11wDx12SC" + start, "Dx11wDx12SC" + end)
        assert fn.index("_DrainForTransition()") < fn.index("_ReleaseInteropBackBuffers()")
    assert bridge.index("_WaitForCopyAllocator(_currentFakeIndex)") < bridge.index("_CopyDx11BackBufferToShared(dx11Index)")
    assert bridge.index("FgQueues22::Defer(this)") < bridge.index("std::erase_if(live")
    assert bridge.count("presentQueue->Wait(_copyFence, _lastInteropCopyFenceValue)")==1
    assert "continuing ResizeBuffers" not in bridge
    assert "FgQueues22::Wait(" not in cut(hooks, "HRESULT FGHooks::FGPresent(", "ULONG FGHooks::hkFGRelease(")

source = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <utility>
#include <vector>
using UINT64=uint64_t; using ULONGLONG=uint64_t; using DWORD=unsigned; using UINT=unsigned;
using HANDLE=void*; using HWND=void*; using HRESULT=int;
constexpr DWORD WAIT_OBJECT_0=0, WAIT_FAILED=0xffffffffU, WAIT_TIMEOUT=258;
constexpr int S_OK=0, E_FAIL=-1, DXGI_ERROR_DEVICE_REMOVED=-2, DXGI_ERROR_WAS_STILL_DRAWING=-3;
constexpr int FALSE=0, D3D12_COMMAND_LIST_TYPE_DIRECT=0, D3D12_FENCE_FLAG_NONE=0;
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...)
#define LOG_DEBUG(...)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(x) (x)
static UINT64 now;
static unsigned wakes, waits, arms, signals;
static bool timeout, lost, failWait, failArm, failSignal, failCreate, failDevice, failEvent;
static UINT64 GetTickCount64(){return now;}
struct ID3D12Fence;
struct Event {ID3D12Fence* current=nullptr;};
static HANDLE CreateEvent(void*,int,int,void*){return failEvent?nullptr:new Event;}
static void CloseHandle(HANDLE h){delete static_cast<Event*>(h);}
struct ID3D12CommandQueue;
struct IUnknown {
    virtual int QueryInterface(ID3D12CommandQueue** p){return -1;}
    int refs=1;
    void AddRef(){++refs;}
    virtual void Release(){assert(refs>0);--refs;}
    virtual ~IUnknown()=default;
    int QueryInterface(IUnknown** p){*p=this;AddRef();return 0;}
};
struct ID3D12Fence: IUnknown {
    UINT64 completed{}, target{}, cost=3;
    UINT64 GetCompletedValue(){return completed;}
    HRESULT SetEventOnCompletion(UINT64 t,HANDLE h){++arms;target=t;static_cast<Event*>(h)->current=this;return failArm?-1:0;}
    bool heap=false;
    void Release() override {IUnknown::Release(); if(!refs&&heap)delete this;}
};
static DWORD WaitForSingleObject(HANDLE h,DWORD ms){
    ++waits;
    assert(ms<=5000 && ms);
    if(failWait)return WAIT_FAILED;
    auto f=static_cast<Event*>(h)->current; assert(f);
    if(wakes){--wakes;++now;return WAIT_OBJECT_0;}
    if(timeout || ms<f->cost){now+=ms;return WAIT_TIMEOUT;}
    now+=f->cost; f->completed=lost?UINT64_MAX:f->target;return WAIT_OBJECT_0;
}
struct ID3D12Device: IUnknown {
    UINT64 cost=3;
    int CreateFence(UINT64,int,ID3D12Fence** p) {
        if(failCreate)return E_FAIL;
        *p=new ID3D12Fence;(*p)->heap=true;(*p)->cost=cost;return 0;
    }
    int GetDeviceRemovedReason(){return lost?DXGI_ERROR_DEVICE_REMOVED:S_OK;}
};
struct ID3D12CommandQueue: IUnknown {
    using IUnknown::QueryInterface;
    ID3D12Device* dev;int type=0;
    explicit ID3D12CommandQueue(ID3D12Device* d):dev(d){}
    int QueryInterface(ID3D12CommandQueue** p){*p=this;AddRef();return 0;}
    struct Description{int Type;};
    Description GetDesc(){return {type};}
    int GetDevice(ID3D12Device** p){if(failDevice)return E_FAIL;*p=dev;dev->AddRef();return 0;}
    int Signal(ID3D12Fence* f,UINT64 t){ ++signals; f->target=t; return failSignal?-1:0; }
};
static void reset(){now=wakes=waits=arms=signals=0;timeout=lost=failWait=failArm=failSignal=failCreate=failDevice=failEvent=false;}
"""
bridge_sections = [cut(bridge,"bool Dx11wDx12SC::_RecoverCopySignal(" if "_RecoverCopySignal(" in bridge else "bool Dx11wDx12SC::_WaitForCopyAllocator(", "bool Dx11wDx12SC::_CopyDx11Shared"),
                   cut(bridge,"bool Dx11wDx12SC::_WaitForCopyQueueIdle(", "HRESULT Dx11wDx12SC::_DrainForTransition" if "_DrainForTransition(" in bridge else "void Dx11wDx12SC::_ReleaseInteropBackBuffers")]
assert all(bridge_sections)
header = root/"hooks/FgQueues22.h"
if header.exists():
    source += '\n#include "hooks/FgQueues22.h"\n'
source += r"""
struct Dx11wDx12SC {
    ID3D12Device dev{};ID3D12CommandQueue q{&dev};
    ID3D12CommandQueue* _dx12CommandQueue=&q;
    Event event{};ID3D12Fence f{};
    ID3D12Fence* _copyFence=&f;
    HANDLE _copyFenceEvent=&event;
    std::vector<UINT64> _copyAllocatorFenceValues{1,2};
    UINT64 _lastInteropCopyFenceValue=2;
    UINT64 _copyFenceValue=2;
    bool _copySignalPending=false;
    IUnknown* _fgSwapChain=nullptr;
    ID3D12Device* _dx12Device=&dev;
    HRESULT _DrainForTransition();
    bool _RecoverCopySignal();
    bool _WaitForCopyAllocator(UINT);
    bool _WaitForCopyQueueIdle();
};
"""
source += '\n'.join(bridge_sections)
if header.exists():
    source += cut(bridge, "HRESULT Dx11wDx12SC::_DrainForTransition", "void Dx11wDx12SC::_ReleaseInteropBackBuffers")
    source += r"""
struct TestFG{
    HWND hwnd=nullptr; bool active=true;
    HWND Hwnd(){return hwnd;}
    bool IsActive(){return active;}
    void Deactivate(){active=false;}
};
struct State{
    TestFG* currentFG=nullptr; IUnknown* currentFGSwapchain=nullptr;
    static State& Instance(){static State instance;return instance;}
};
struct Config{
    struct Flag{bool flag=false; bool value_or_default(){return flag;}} FGPreserveSwapChain;
    static Config* Instance(){static Config config;return &config;}
};
"""
    source += cut(hooks, "static HRESULT PrepareReplacement(", "static bool CheckForFGStatus()")
source += r"""
int main(){
    for(bool drain:{false,true}){
        for(unsigned i=0;i!=10;++i){
            reset();Dx11wDx12SC b;
            timeout=true;
            assert(!b._WaitForCopyAllocator(0));
            reset(); b.f.completed=1;
            wakes=i==0?1:i==1?7:i==2?6000:0;timeout=i==0||i==3;failWait=i==4;failArm=i==5;
            if(i==6)b.f.completed=UINT64_MAX;
            if(i==7)lost=true;
            if(i==8)b.f.completed=2;
            const bool result=drain?b._WaitForCopyQueueIdle():b._WaitForCopyAllocator(1);
            assert(result==(i==1||i==8||i==9));
            assert(now<=5000);
            if(result)assert(b.f.completed==2);
            if(!result||!drain)assert(b._lastInteropCopyFenceValue==2&&b._copyAllocatorFenceValues[1]==2);
            else assert(!b._lastInteropCopyFenceValue&&!b._copyAllocatorFenceValues[1]);
        }
    }
    reset();Dx11wDx12SC b;
    assert(!b._WaitForCopyAllocator(2));
    b._copyFence=nullptr;assert(!b._WaitForCopyAllocator(1)&&!b._WaitForCopyQueueIdle());
    b._copyFence=&b.f;b._copySignalPending=true;failSignal=true;
    assert(!b._WaitForCopyAllocator(1)&&!b._WaitForCopyQueueIdle()&&b._copySignalPending&&b._lastInteropCopyFenceValue==2);
    failSignal=false;assert(b._WaitForCopyQueueIdle()&&!b._copySignalPending&&b._lastInteropCopyFenceValue==0);
    puts("DX11 allocator and queue completion verified");

    using namespace FgQueues22;
    ID3D12Device dev{},alternate{};ID3D12CommandQueue game(&dev),present(&dev),foreign(&alternate),compute(&dev);
    compute.type=2;
    IUnknown chain{},other{};HWND window=&chain;
    auto install=[&](ID3D12CommandQueue* second,bool preserve=false){
        Capture begin(window);assert(begin.acquired);
        Capture overlap(window);assert(!overlap.acquired);
        Observe(&other,&present);if(second)Observe(window,second);
        begin.Publish(&chain,&game,preserve);
    };
    for(auto queue:{&game,&foreign,&compute,&present}){
        reset();install(queue);
        Scope tx;
        assert(Wait(&chain,tx)==S_OK);
        assert(signals==(queue==&present?2u:1u));
        assert(Wait(&other,tx)==S_OK);
        {Scope inner; assert(Wait(&chain,inner)==S_OK);assert(signals==(queue==&present?2u:1u));}
        Forget(&chain);assert(game.refs==1&&present.refs==1&&foreign.refs==1&&compute.refs==1);
    }
    install(&present);install(nullptr,true);assert(Snapshot(&chain).present.get()==&present);
    install(nullptr);assert(!Snapshot(&chain).present);
    install(&present);
    for(int i=0;i!=10;++i){
        reset();Scope tx;dev.cost=3000;
        if(i==1)failSignal=true;
        if(i==2)failWait=true;
        if(i==3)failArm=true;
        if(i==4)lost=true;
        if(i==5){wakes=400;dev.cost=5;}
        if(i==6)timeout=true;
        if(i==7)failDevice=true;
        if(i==8)failCreate=true;
        if(i==9)failEvent=true;
        auto result=Wait(&chain,tx);
        assert(now<=5000);
        if(i==5)assert(result==S_OK&&now==410&&arms==2);
        else if(i==4)assert(result==DXGI_ERROR_DEVICE_REMOVED);
        else assert(FAILED(result));
        if(i==0||i==6)assert(now==5000);
    }
    Forget(&chain);
    assert(game.refs==1&&present.refs==1&&dev.refs==1&&alternate.refs==1);
    for(int i=0;i!=20000;++i){
        reset();install(i%2?&present:&game);Scope tx;dev.cost=2;wakes=i%8;
        assert(Wait(&chain,tx)==S_OK&&signals==(i%2?2u:1u));
        Forget(&chain);
        assert(game.refs==1&&present.refs==1&&dev.refs==1);
    }
    // A new generation can have exactly the old address. A nested operation
    // must not inherit the old completion certificate in that case.
    {
        reset(); install(&game); Scope old;
        assert(Wait(&chain,old)==S_OK&&signals==1);
        install(&present); Scope fresh;
        assert(Wait(&chain,fresh)==S_OK&&signals==3);
    }
    // Actual DX11 transition path, distinct copy queue. Both FG fences and
    // an unfinished copy must share the same 5000 ms transaction.
    {
        reset(); Scope tx; dev.cost=2000;
        Dx11wDx12SC d; d._fgSwapChain=&chain; d.f.cost=1500;
        assert(d._DrainForTransition()==DXGI_ERROR_WAS_STILL_DRAWING&&now==5000);
        assert(d._lastInteropCopyFenceValue==2&&d._copyAllocatorFenceValues[1]==2);
        assert(signals==2);
        d.f.completed=2;
        assert(d._DrainForTransition()==S_OK&&!d._lastInteropCopyFenceValue&&signals==2);
    }
    {
        reset(); Scope tx; dev.cost=1;
        Dx11wDx12SC d;d._fgSwapChain=&chain;d.f.completed=UINT64_MAX;
        assert(d._DrainForTransition()==DXGI_ERROR_DEVICE_REMOVED);
        assert(d._lastInteropCopyFenceValue==2);
    }
    TestFG fg{window};State::Instance()={&fg,&chain};
    bool preserve=false;
    {
        reset(); Scope tx; Config::Instance()->FGPreserveSwapChain.flag=true;
        assert(PrepareReplacement(window,preserve,tx)==S_OK&&preserve&&!signals&&fg.active);
        assert(Snapshot(&chain).present.get()==&present);
    }
    {
        reset(); Scope tx; Config::Instance()->FGPreserveSwapChain.flag=false; timeout=true;
        assert(FAILED(PrepareReplacement(window,preserve,tx))&&!preserve&&!fg.active);
        assert(Snapshot(&chain).present.get()==&present);
    }
    {
        reset(); Scope tx;
        assert(PrepareReplacement(window,preserve,tx)==S_OK&&!preserve&&signals==2);
        assert(!Snapshot(&chain).game&&!Snapshot(&chain).present&&game.refs==1&&present.refs==1);
    }
    struct RetryObject: IUnknown{
        bool busy=true;
        void Release() override {
            if(busy){Defer(this);return;}
            IUnknown::Release();
        }
    } item;
    Defer(&item);assert(!Retry()&&item.refs==1);
    item.busy=false;assert(Retry()&&item.refs==0);assert(Retry()&&item.refs==0);
    puts("FG queue lifecycle, stale signals, device removal, shared deadline and 20000 recreations verified");

}
"""
# The historical 2.1.17 tree has neither queue registry nor recovery entry
# points. Its real allocator and idle methods still compile and exercise the
# exact stale-signal sequence above, so a red run is a behavioural failure.
if not header.exists():
    source = source[:source.index("    b._copyFence=&b.f;")] + "\n}\n"
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)/"queues22"
    subprocess.run(CXX+["-no-pie","-I",str(root),"-x","c++","-","-o",str(out)],input=source,text=True,check=True)
    subprocess.run([str(out)],check=True)
