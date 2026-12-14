// Actual direct queue and fences. Hold work behind an unsignalled gate, poll
// the production markers, then unblock it. No game, AMD or Intel DLL required.
#include <windows.h>
#include <dxgi1_4.h>
#include <psapi.h>
#pragma comment(lib, "psapi.lib")
#include "../OptiScaler/upscalers/Dx12Retirement.h"
#include <cstdio>
#include <vector>
#include <utility>
#include <thread>
#include <cstring>

using Microsoft::WRL::ComPtr;
#define CHECK(expr) do { if (!(expr)) { std::printf("failed line %d: %s\n", __LINE__, #expr); return 1; } } while (0)

// Execute real copies on the last usable pixel of a 4K output and two changing
// guide views. Old and new sets overlap. Check the previous set's readback
// only after its queue marker, with every second submission artificially gated.
static int Soak(ID3D12Device* device, ID3D12CommandQueue* queue, ID3D12Fence* gate, HANDLE done, int seconds)
{
    using namespace Dx12Retirement;
    struct Images
    {
        ComPtr<ID3D12Resource> tex[3];
        UINT w[3], h[3];
        Marker marker;
    };
    const DXGI_FORMAT formats[] = {DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_R32_FLOAT, DXGI_FORMAT_R16G16_FLOAT};
    auto make = [&](D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES initial, DXGI_FORMAT format,
                    UINT w, UINT h, ComPtr<ID3D12Resource>& result)
    {
        D3D12_HEAP_PROPERTIES props {};
        props.Type = heap;
        props.CreationNodeMask = props.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC d {};
        const bool buffer = format == DXGI_FORMAT_UNKNOWN;
        d.Dimension = buffer ? D3D12_RESOURCE_DIMENSION_BUFFER : D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = w;
        d.Height = h;
        d.DepthOrArraySize = d.MipLevels = d.SampleDesc.Count = 1;
        d.Layout = buffer ? D3D12_TEXTURE_LAYOUT_ROW_MAJOR : D3D12_TEXTURE_LAYOUT_UNKNOWN;
        d.Format = format;
        return device->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &d, initial, nullptr,
                                               IID_PPV_ARGS(&result));
    };
    ComPtr<ID3D12Resource> upload, read;
    CHECK(SUCCEEDED(make(D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, DXGI_FORMAT_UNKNOWN, 1536, 1, upload)));
    CHECK(SUCCEEDED(make(D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, DXGI_FORMAT_UNKNOWN, 1536, 1, read)));
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    CHECK(SUCCEEDED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator))));
    CHECK(SUCCEEDED(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&cmd))));
    CHECK(SUCCEEDED(cmd->Close()));
    auto create = [&](Images& images, unsigned index)
    {
        const bool quality = (index & 1) != 0;
        const UINT w = quality ? 2558 : 1920, h = quality ? 1439 : 1080;
        for (unsigned k=0; k<3; ++k)
        {
            images.w[k] = k==0 ? 3840 : w;
            images.h[k] = k==0 ? 2160 : h;
            const bool pooledDepth = k==1 && (quality || (index%4==2));
            if (FAILED(make(D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_COPY_DEST, formats[k],
                            pooledDepth ? 2560 : images.w[k], pooledDepth ? 1440 : images.h[k], images.tex[k])))
                return false;
        }
        return true;
    };
    Images active {};
    CHECK(create(active, 0));
    unsigned n = 0;
    const ULONGLONG start = GetTickCount64();
    ULONGLONG report = start;
    const auto privateMiB = []() -> unsigned long long {
        PROCESS_MEMORY_COUNTERS_EX counters {};
        if (!GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters),
                                  sizeof(counters)))
            return 0;
        return counters.PrivateUsage >> 20;
    };
    do
    {
        Images old = std::move(active);
        CHECK(create(active, ++n));
        CHECK(SUCCEEDED(allocator->Reset()));
        CHECK(SUCCEEDED(cmd->Reset(allocator.Get(), nullptr)));
        D3D12_RANGE none {0, 0};
        void* mapped = nullptr;
        CHECK(SUCCEEDED(upload->Map(0, &none, &mapped)));
        for (UINT k=0; k<3; ++k)
        {
            static_cast<UINT*>(mapped)[k*128] = n*4+k;
            D3D12_TEXTURE_COPY_LOCATION pixel {}, texture {};
            pixel.pResource = upload.Get();
            pixel.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            pixel.PlacedFootprint.Offset = k*512;
            pixel.PlacedFootprint.Footprint = {formats[k], 1, 1, 1, 256};
            texture.pResource = old.tex[k].Get();
            texture.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            texture.SubresourceIndex = 0;
            const auto x = old.w[k]-1, y = old.h[k]-1;
            cmd->CopyTextureRegion(&texture, x, y, 0, &pixel, nullptr);
            D3D12_RESOURCE_BARRIER transition {};
            transition.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            transition.Transition = {texture.pResource, 0, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE};
            cmd->ResourceBarrier(1, &transition);
            pixel.pResource = read.Get();
            D3D12_BOX region {x,y,0,x+1,y+1,1};
            cmd->CopyTextureRegion(&pixel, 0, 0, 0, &texture, &region);
        }
        upload->Unmap(0, nullptr);
        // Reset reopens the list on every iteration. Both submission paths
        // require a closed list, including the first ungated copy.
        CHECK(SUCCEEDED(cmd->Close()));
        const bool gated = n%2==0;
        const UINT64 target = 20ull + 2ull*n;
        ID3D12CommandList* lists[] = {cmd.Get()};
        // ExecuteCommandLists on a software adapter can wait for queue
        // progress itself. Its prerequisite must not depend on it returning.
        if (gated && n<=16)
        {
            CHECK(SUCCEEDED(queue->Wait(gate, target-1)));
            HRESULT released = E_FAIL;
            const auto submitted = GetTickCount64();
            std::thread producer([&] {
                Sleep(64);
                released = gate->Signal(target-1);
            });
            queue->ExecuteCommandLists(1, lists);
            const auto duration = GetTickCount64()-submitted;
            producer.join();
            std::printf("WARP pre-submit wait: iteration=%u submit_ms=%llu producer=0x%08X\n",
                        n, duration, unsigned(released));
            CHECK(SUCCEEDED(released));
        }
        else
            queue->ExecuteCommandLists(1, lists);

        // Hold retirement separately, behind the actual copies. Always
        // require a pending fence here, even if submission was synchronous.
        if (gated)
            CHECK(SUCCEEDED(queue->Wait(gate, target)));
        const bool marked = old.marker.Arm(device, queue);
        const bool pending = old.marker.Pending();
        if (!marked || (gated && !pending))
            std::printf("WARP iteration=%u marked=%d pending=%d gated=%d device=0x%08X gate=%llu target=%llu\n",
                        n, marked, pending, gated, unsigned(device->GetDeviceRemovedReason()),
                        gate->GetCompletedValue(), target);
        if (gated)
            CHECK(SUCCEEDED(gate->Signal(target)));
        CHECK(marked);
        CHECK(!gated || pending);
        CHECK(SUCCEEDED(old.marker.fence->SetEventOnCompletion(1, done)));
        CHECK(WaitForSingleObject(done, 10000)==WAIT_OBJECT_0);
        CHECK(!old.marker.Pending() && FrameComplete(old.marker.fence->GetCompletedValue(), 1));
        CHECK(SUCCEEDED(device->GetDeviceRemovedReason()));
        D3D12_RANGE bytes {0, 1028};
        CHECK(SUCCEEDED(read->Map(0, &bytes, &mapped)));
        for (UINT k=0; k<3; ++k)
            CHECK(static_cast<const UINT*>(mapped)[k*128] == n*4+k);
        read->Unmap(0, &none);
        if (GetTickCount64() - report >= 30000)
        {
            report = GetTickCount64();
            std::printf("WARP elapsed=%llu ms transitions=%u process-private=%llu MiB\n", report-start, n, privateMiB());
            std::fflush(stdout);
        }
    } while (n < 32 || GetTickCount64()-start < seconds*1000ull);
    std::printf("WARP elapsed=%llu ms transitions=%u verified pixels=%u gated=%u\n",
                GetTickCount64()-start, n, 3*n, n/2);
    return 0;
}

int main(int argc, char** argv)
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
    CHECK(Soak(device.Get(), queue.Get(), gate.Get(), done, argc>1 && std::strcmp(argv[1], "--long")==0 ? 300 : 0)==0);
    CloseHandle(done);
    std::puts("320 queued retirements pending before signal and complete after signal; removed device rejected");
}
