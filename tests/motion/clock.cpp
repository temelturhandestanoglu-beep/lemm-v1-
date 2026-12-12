// GPL-3.0. Validate the actual timestamp query pair and the 1440p path on a software device.
// Timing on WARP is not a cost estimate for the target card.
#include "../../OptiScaler/dlssnr/amd/MotionRepair.h"
#include <dxgi1_4.h>
#include <cstdio>
#include <cstdlib>

using Microsoft::WRL::ComPtr;

static void Require(bool ok)
{
    if (!ok)
        std::abort();
}

int main()
{
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    ComPtr<ID3D12Device> device;
    Require(SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))));
    Require(SUCCEEDED(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp))));
    Require(SUCCEEDED(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device))));
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    D3D12_COMMAND_QUEUE_DESC q {};
    Require(SUCCEEDED(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue))));
    Require(SUCCEEDED(device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator))));
    Require(SUCCEEDED(device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list))));
    Require(SUCCEEDED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))));
    constexpr UINT w = 2560, h = 1440;
    auto texture = [&](DXGI_FORMAT format) {
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = w;
        d.Height = h;
        d.SampleDesc.Count = d.MipLevels = d.DepthOrArraySize = 1;
        d.Format = format;
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        ComPtr<ID3D12Resource> r;
        Require(SUCCEEDED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d,
                                                          D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr,
                                                          IID_PPV_ARGS(&r))));
        return r;
    };
    const auto colour = texture(DXGI_FORMAT_B8G8R8A8_UNORM);
    const auto flow = texture(DXGI_FORMAT_R16G16_FLOAT);
    LemmyMotion::Repair pass;
    LemmyMotion::Request request { 1, 1, 0, 1, list.Get(), true };
    auto run = [&] {
        return pass.Record(device.Get(), list.Get(), colour.Get(), flow.Get(), w, h, request, queue.Get());
    };
    Require(!run() && !pass.Ready());
    request.generated = 3;
    Require(!run() && pass.Ready());
    request.menu = false;
    LemmyMotion::Timer clock;
    Require(clock.Init(device.Get(), queue.Get()));
    clock.Begin(list.Get());
    Require(!run()); // Warm up, original motion only.
    clock.End(list.Get());
    Require(SUCCEEDED(list->Close()));
    ID3D12CommandList* lists[] = { list.Get() };
    queue->ExecuteCommandLists(1, lists);
    Require(SUCCEEDED(queue->Signal(fence.Get(), 1)));
    Require(SUCCEEDED(fence->SetEventOnCompletion(1, nullptr)));
    Require(fence->GetCompletedValue() == 1 && device->GetDeviceRemovedReason() == S_OK);
    LemmyMotion::Budget budget;
    clock.Consume(budget);
    Require(clock.Valid());
    Require(SUCCEEDED(allocator->Reset()) && SUCCEEDED(list->Reset(allocator.Get(), nullptr)));
    request.ms += 33;
    ++request.number;
    const bool applied = run();
    Require(applied != pass.Suspended());
    Require(SUCCEEDED(list->Close()));
    queue->ExecuteCommandLists(1, lists);
    Require(SUCCEEDED(queue->Signal(fence.Get(), 2)));
    Require(SUCCEEDED(fence->SetEventOnCompletion(2, nullptr)));
    Require(fence->GetCompletedValue() == 2 && device->GetDeviceRemovedReason() == S_OK);
    std::puts("PASS WARP BGRA 2560x1440, two query pairs, warmup, 2x bypass, cost guard");
}
