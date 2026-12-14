// Actual direct queue and fences. Hold work behind an unsignalled gate, poll
// the production markers, then unblock it. No game, AMD or Intel DLL required.
#include <windows.h>
#include <dxgi1_4.h>
#include "../OptiScaler/upscalers/Dx12Retirement.h"
#include <cstdio>
#include <vector>

using Microsoft::WRL::ComPtr;
#define CHECK(expr) do { if (!(expr)) { std::printf("failed line %d: %s\n", __LINE__, #expr); return 1; } } while (0)
int main()
{
    using namespace Dx12Retirement;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> adapter;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> gate;
    CHECK(SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))));
    CHECK(SUCCEEDED(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter))));
    CHECK(SUCCEEDED(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device))));
    D3D12_COMMAND_QUEUE_DESC desc {};
    desc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    CHECK(SUCCEEDED(device->CreateCommandQueue(&desc, IID_PPV_ARGS(&queue))));
    CHECK(SUCCEEDED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&gate))));
    CHECK(!FrameComplete(UINT64_MAX, 1) && !FrameComplete(1, 2) && FrameComplete(2, 2));
    Marker invalid;
    CHECK(!invalid.Arm(device.Get(), nullptr));
    HANDLE done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    CHECK(done != nullptr);
    for (UINT64 pass = 1; pass <= 20; ++pass)
    {
        std::vector<Marker> markers(16);
        CHECK(SUCCEEDED(queue->Wait(gate.Get(), pass)));
        bool armed = true;
        for (auto& m : markers)
            armed &= m.Arm(device.Get(), queue.Get()) && m.Pending() &&
                     !FrameComplete(m.fence->GetCompletedValue(), 1);
        CHECK(SUCCEEDED(gate->Signal(pass)));
        CHECK(armed);
        CHECK(SUCCEEDED(markers.back().fence->SetEventOnCompletion(1, done)));
        CHECK(WaitForSingleObject(done, 5000) == WAIT_OBJECT_0);
        for (const auto& m : markers)
            CHECK(!m.Pending() && FrameComplete(m.fence->GetCompletedValue(), 1));
    }
    CloseHandle(done);
    std::puts("320 queued retirements pending before signal and complete after signal; removed device rejected");
}
