"""Exercise the actual Present wait with Win32 auto-reset events and a D3D12 WARP fence."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler'
present = (root / 'dlssnr/amd/PresentExperimental.h').read_text(encoding='utf-8-sig')
retire = (root / 'upscalers/Dx12Retirement.h').read_text(encoding='utf-8-sig')
wait = present[present.index('    bool WaitForFrame('):present.index('    void TimedOut(')]
done = retire[retire.index('inline bool FrameComplete('):retire.index('} // namespace Dx12Retirement')]
cpp = r"""
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <utility>
#include <cstdint>
#include "with_dx12/BridgeFence220.h"
#include <cassert>
#include <cstdio>
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3d12.lib")
using Microsoft::WRL::ComPtr;
namespace Dx12Retirement {
@DONE@
}
namespace DlssNr::Perf212 {
enum class Stage { Wait };
struct Scope { explicit Scope(Stage) {} };
}
unsigned created=0, closed=0;
struct Fence {
    ComPtr<ID3D12Fence> target;
    ComPtr<ID3D12CommandQueue> queue;
    unsigned armed=0;
    bool completeOnArm=true;
    UINT64 GetCompletedValue() { return target->GetCompletedValue(); }
    HRESULT SetEventOnCompletion(UINT64 value, HANDLE event) {
        ++armed;
        const auto hr=target->SetEventOnCompletion(value,event);
        if (FAILED(hr) || !completeOnArm) return hr;
        return queue->Signal(target.Get(),value);
    }
};
struct Context {
    Fence* fence;
    UINT64 serial=0;
    explicit Context(Fence* f):fence(f){}
    HANDLE CreateEventW(LPSECURITY_ATTRIBUTES a, BOOL manual, BOOL set, LPCWSTR name) {
        assert(!manual && !set && !name);
        ++created;
        return ::CreateEventW(a,manual,set,name);
    }
    void CloseHandle(HANDLE h) { assert(::CloseHandle(h)); ++closed; }
@WAIT@
};
int main() {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    ComPtr<ID3D12Device> d;
    assert(SUCCEEDED(CreateDXGIFactory2(0,IID_PPV_ARGS(&factory))));
    assert(SUCCEEDED(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp))));
    assert(SUCCEEDED(D3D12CreateDevice(warp.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&d))));
    Fence f;
    D3D12_COMMAND_QUEUE_DESC desc{};
    assert(SUCCEEDED(d->CreateCommandQueue(&desc,IID_PPV_ARGS(&f.queue))));
    assert(SUCCEEDED(d->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&f.target))));
    {
        Context c(&f);
        for (unsigned i=0;i<4096;++i) {
            ++c.serial;
            assert(c.WaitForFrame());
            assert(c.WaitForFrame(0)); // Completed fast path.
        }
        assert(f.armed==4096 && created==1 && !closed);
        f.completeOnArm=false;
        ++c.serial;
        assert(!c.WaitForFrame(0) && closed==1 && !c.idleCompletion);
        assert(SUCCEEDED(f.target->Signal(c.serial))); // Delayed completion of abandoned wait.
        ++c.serial;
        assert(!c.WaitForFrame(0) && created==2 && closed==2 && !c.idleCompletion);
        assert(SUCCEEDED(f.target->Signal(c.serial)));
        f.completeOnArm=true;
        ++c.serial;
        assert(c.WaitForFrame() && created==3 && closed==2);
    }
    assert(closed==created);
    // A real abandoned registration, completed after its wait timed out.
    // Its signal is now pending while we wait for a newer, uncompleted value.
    ComPtr<ID3D12Fence> bridge;
    assert(SUCCEEDED(d->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&bridge))));
    HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    assert(event);
    for(UINT64 i=1;i<=32;i+=2){
        assert(SUCCEEDED(bridge->SetEventOnCompletion(i,event)));
        assert(BridgeFence220::WaitArmed(bridge.Get(),event,i,0)==WAIT_TIMEOUT);
        assert(SUCCEEDED(bridge->Signal(i)));
        assert(SUCCEEDED(bridge->SetEventOnCompletion(i+1,event)));
        assert(BridgeFence220::WaitArmed(bridge.Get(),event,i+1,15)==WAIT_TIMEOUT);
        assert(bridge->GetCompletedValue()==i);
        assert(SUCCEEDED(f.queue->Signal(bridge.Get(),i+1)));
        assert(BridgeFence220::WaitArmed(bridge.Get(),event,i+1,5000)==WAIT_OBJECT_0);
        assert(bridge->GetCompletedValue()==i+1);
    }
    assert(CloseHandle(event));
    std::puts("PASS DX11 bridge WARP: 16 late registrations rejected, 16 actual queue completions accepted");
    std::puts("PASS WARP 4096 pending and 4096 ready, one event, two late signals isolated, all handles closed");
}
"""
with tempfile.TemporaryDirectory() as t:
    p = Path(t)
    (p / 'wait.cpp').write_text(cpp.replace('@DONE@', done).replace('@WAIT@', wait), encoding='utf-8')
    subprocess.run(['cl','/nologo','/std:c++20','/utf-8','/EHsc','/O2','/UNDEBUG','/I'+str(root),'wait.cpp'], cwd=p, check=True)
    subprocess.run([str(p/'wait.exe')], cwd=p, check=True, timeout=120)
