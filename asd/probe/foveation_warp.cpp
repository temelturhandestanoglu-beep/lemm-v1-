// Offscreen Windows CI test of the product's actual descriptors, barriers and shaders.
#include <windows.h>
#include <dxgi1_4.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dlssnr/amd/Foveation.h>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>

using Microsoft::WRL::ComPtr;
using namespace AmdPreSr;

static void check(HRESULT hr) {
    if (FAILED(hr)) {
        std::printf("D3D12 failure 0x%08lX\n", static_cast<unsigned long>(hr));
        throw std::runtime_error("D3D12 call failed");
    }
}

int main() try {
    ComPtr<ID3D12Debug> debug;
    if (SUCCEEDED(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)))) debug->EnableDebugLayer();
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> warp;
    ComPtr<ID3D12Device> device;
    check(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)));
    check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)));
    check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)));
    ComPtr<ID3D12InfoQueue> info;
    if (debug) check(device.As(&info));

    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    D3D12_COMMAND_QUEUE_DESC q{};
    q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)));
    check(device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)));
    check(device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
    check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
    std::unique_ptr<void, decltype(&CloseHandle)> event(CreateEventW(nullptr, FALSE, FALSE, nullptr), CloseHandle);
    if (!event) throw std::runtime_error("fence event");

    constexpr UINT width = 320, height = 192, pitch = width * 4, plane = pitch * height;
    static_assert(pitch % D3D12_TEXTURE_DATA_PITCH_ALIGNMENT == 0);
    static_assert(plane % D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT == 0);
    constexpr auto rt = D3D12_RESOURCE_STATE_RENDER_TARGET;
    constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto allocate = [&](DXGI_FORMAT fmt) {
        const bool buffer = fmt == DXGI_FORMAT_UNKNOWN;
        D3D12_HEAP_PROPERTIES hp{};
        hp.Type = buffer ? D3D12_HEAP_TYPE_READBACK : D3D12_HEAP_TYPE_DEFAULT;
        hp.CreationNodeMask = hp.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC d{};
        d.Dimension = buffer ? D3D12_RESOURCE_DIMENSION_BUFFER : D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = buffer ? plane * 4 : width;
        d.Height = buffer ? 1 : height;
        d.DepthOrArraySize = d.MipLevels = d.SampleDesc.Count = 1;
        d.Format = fmt;
        d.Layout = buffer ? D3D12_TEXTURE_LAYOUT_ROW_MAJOR : D3D12_TEXTURE_LAYOUT_UNKNOWN;
        d.Flags = buffer ? D3D12_RESOURCE_FLAG_NONE : D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        ComPtr<ID3D12Resource> r;
        check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d,
              buffer ? D3D12_RESOURCE_STATE_COPY_DEST : rt, nullptr, IID_PPV_ARGS(&r)));
        return r;
    };
    auto colour = allocate(DXGI_FORMAT_R8G8B8A8_UNORM);
    auto depth = allocate(DXGI_FORMAT_R32_FLOAT);
    auto buffer = allocate(DXGI_FORMAT_UNKNOWN);
    ComPtr<ID3D12DescriptorHeap> heap;
    D3D12_DESCRIPTOR_HEAP_DESC hd{};
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
    hd.NumDescriptors = 2;
    check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
    const auto rgb = heap->GetCPUDescriptorHandleForHeapStart();
    auto z = rgb;
    z.ptr += device->GetDescriptorHandleIncrementSize(hd.Type);
    device->CreateRenderTargetView(colour.Get(), nullptr, rgb);
    device->CreateRenderTargetView(depth.Get(), nullptr, z);

    auto copy = [&](ID3D12Resource* r, DXGI_FORMAT fmt, UINT w, UINT h, UINT offset, UINT bytesPerRow) {
        const auto d = r->GetDesc();
        if (d.Format != fmt || d.Width != w || d.Height != h) throw std::runtime_error("output shape");
        D3D12_TEXTURE_COPY_LOCATION src{}, dst{};
        src.pResource = r;
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = buffer.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint = {offset, {fmt, w, h, 1, bytesPerRow}};
        D3D12_RESOURCE_BARRIER b{};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = {r, 0, read, D3D12_RESOURCE_STATE_COPY_SOURCE};
        list->ResourceBarrier(1, &b);
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        std::swap(b.Transition.StateBefore, b.Transition.StateAfter);
        list->ResourceBarrier(1, &b);
    };

    Foveation::Passes passes(device.Get());
    unsigned colours = 0, depths = 0, restored = 0;
    // Three-frame cycle vs eight descriptor slots. Change the grid both
    // with and without depth. Each upload has a different reference value.
    for (UINT i = 0; i < 12; ++i) {
        if (i) {
            check(allocator->Reset());
            check(list->Reset(allocator.Get(), nullptr));
        }
        const bool hasDepth = i % 3 == 1;
        const float rgba[] = {float(i & 1), float((i >> 1) & 1), float((i >> 2) & 1), 1.f};
        const float sample[] = {float(i + 1) / 16.f, 0, 0, 0};
        list->ClearRenderTargetView(rgb, rgba, 0, nullptr);
        list->ClearRenderTargetView(z, sample, 0, nullptr);
        Frame f{};
        f.colour = colour.Get();
        f.depth = hasDepth ? depth.Get() : nullptr;
        f.width = width;
        f.height = height;
        f.colourState = f.depthState = rt;
        const auto grid = Foveation::MakeGrid(width, height, Foveation::Preset(i >= 5 && i < 10 ? 2 : 3));
        if (!grid.Active()) throw std::runtime_error("inactive grid");
        const auto out = passes.Warp(list.Get(), f, grid);
        if (!out.colour || out.colourState != read || bool(out.depth) != hasDepth || out.depthState != read ||
            out.width != grid.workWidth || out.height != grid.workHeight) throw std::runtime_error("warp frame");
        // Feeding the warped colour back unchanged gives a zero residual.
        auto* full = passes.Unwarp(list.Get(), f, out.colour);
        copy(out.colour, DXGI_FORMAT_R8G8B8A8_UNORM, out.width, out.height, 0, pitch);
        if (hasDepth) copy(out.depth, DXGI_FORMAT_R32_FLOAT, out.width, out.height, plane, pitch);
        copy(full, DXGI_FORMAT_R16G16B16A16_FLOAT, width, height, 2 * plane, 2 * pitch);
        check(list->Close());
        ID3D12CommandList* work[] = {list.Get()};
        queue->ExecuteCommandLists(1, work);
        check(queue->Signal(fence.Get(), i + 1));
        check(fence->SetEventOnCompletion(i + 1, event.get()));
        if (WaitForSingleObject(event.get(), 15000) != WAIT_OBJECT_0) throw std::runtime_error("WARP fence timeout");
        check(device->GetDeviceRemovedReason());
        if (fence->GetCompletedValue() != i + 1) throw std::runtime_error("incomplete WARP frame");

        D3D12_RANGE range{0, 4 * plane}, noWrite{};
        void* mapped = nullptr;
        check(buffer->Map(0, &range, &mapped));
        auto* bytes = static_cast<const unsigned char*>(mapped);
        bool ok = true;
        for (UINT y = 0; y < out.height; ++y) for (UINT x = 0; x < out.width; ++x) {
            const UINT at = y * pitch + x * 4;
            for (UINT c = 0; c < 4; ++c) ok &= bytes[at + c] == 255 * rgba[c];
            ++colours;
            if (hasDepth) {
                ok &= std::memcmp(bytes + plane + at, sample, sizeof(float)) == 0;
                ++depths;
            }
        }
        for (UINT p = 0; p < width * height; ++p) {
            for (UINT c = 0; c < 4; ++c) {
                const uint16_t half = rgba[c] ? 0x3c00 : 0;
                ok &= std::memcmp(bytes + 2 * plane + p * 8 + c * 2, &half, sizeof half) == 0;
            }
            ++restored;
        }
        buffer->Unmap(0, &noWrite);
        if (!ok) throw std::runtime_error("WARP pixel mismatch at frame " + std::to_string(i));
    }
    if (info) {
        for (UINT64 i = 0; i < info->GetNumStoredMessages(); ++i) {
            SIZE_T n = 0;
            check(info->GetMessage(i, nullptr, &n));
            std::vector<unsigned char> bytes(n);
            auto* msg = reinterpret_cast<D3D12_MESSAGE*>(bytes.data());
            check(info->GetMessage(i, msg, &n));
            if (msg->Severity <= D3D12_MESSAGE_SEVERITY_ERROR) throw std::runtime_error(msg->pDescription);
        }
    }
    std::printf("FOVEATION WARP PASS frames=12 null=8 depth=4 colours=%u depths=%u restored=%u debug=%d\n",
                colours, depths, restored, info.Get() ? 1 : 0);
    return 0;
} catch (const std::exception& e) {
    std::printf("FOVEATION WARP FAIL %s\n", e.what());
    return 1;
}
