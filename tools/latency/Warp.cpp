#include "Channel.h"
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cassert>
using Microsoft::WRL::ComPtr;
int main()
{
    latency::Row r{};
    latency::channel=latency::connect(GetCurrentProcessId(),true);
    auto view=latency::connect(GetCurrentProcessId(),false);
    assert(view && latency::channel && !view->mode);
    for(int i=0;i<520;i++) {r.id=i;view->proxy.put(r);}
    assert(view->proxy.drops==9);
    for(int i=0;i<511;i++) assert(latency::channel->proxy.take(r) && r.id==i);
    assert(!view->proxy.take(r));
    ComPtr<IDXGIFactory4> f;
    ComPtr<IDXGIAdapter> w;
    ComPtr<ID3D12Device> d;
    ComPtr<ID3D12CommandQueue> q;
    ComPtr<ID3D12Fence> fence;
    D3D12_COMMAND_QUEUE_DESC desc{};
    assert(SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&f))));
    assert(SUCCEEDED(f->EnumWarpAdapter(IID_PPV_ARGS(&w))));
    assert(SUCCEEDED(D3D12CreateDevice(w.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&d))));
    assert(SUCCEEDED(d->CreateCommandQueue(&desc,IID_PPV_ARGS(&q))));
    assert(SUCCEEDED(d->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence))));
    HANDLE done=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    assert(done);
    for(unsigned i=1;i<=4096;++i)
    {
        assert(fence->GetCompletedValue()==i-1);
        assert(SUCCEEDED(q->Signal(fence.Get(),i)));
        r.id=i;
        view->proxy.put(r);
        assert(SUCCEEDED(fence->SetEventOnCompletion(i,done)));
        assert(WaitForSingleObject(done,5000)==WAIT_OBJECT_0);
        assert(latency::channel->proxy.take(r) && r.id==i && fence->GetCompletedValue()==i);
    }
    CloseHandle(done);
    puts("WARP: 4096 ordered fence and IPC handoffs; overflow 9/9 accounted");
}
