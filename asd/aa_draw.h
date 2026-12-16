#pragma once
// AA. Offscreen WARP comparison for the fixed Microsoft MIT sample profile.
// Included after the lab helpers. No swap chain, hardware or user assets.
#include <array>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <vector>

namespace aa {

class Draw {
    using Resource = ComPtr<ID3D12Resource>;
    static constexpr UINT side = 64;
    static constexpr UINT inputPitch = 4 * side;
    static constexpr UINT imageStart = 1024;
    static_assert(inputPitch % D3D12_TEXTURE_DATA_PITCH_ALIGNMENT == 0);
    static_assert(imageStart % D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT == 0);

    ComPtr<ID3D12Device2> device;
    ComPtr<ID3D12RootSignature> signature;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    UINT64 completed = 0;
    std::unique_ptr<void, decltype(&CloseHandle)> event{nullptr, &CloseHandle};
    ComPtr<ID3D12DescriptorHeap> views, outputs;
    Resource upload, source, readback;
    struct Surface {
        DXGI_FORMAT fmt;
        UINT samples;
        Resource target, resolved;
    };
    std::vector<Surface> surfaces;

    Resource allocate(const D3D12_RESOURCE_DESC& desc, D3D12_HEAP_TYPE type,
                      D3D12_RESOURCE_STATES initial) {
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type = type;
        heap.CreationNodeMask = heap.VisibleNodeMask = 1;
        Resource result;
        require_ok("AA allocate", device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE,
            &desc, initial, nullptr, IID_PPV_ARGS(&result)));
        return result;
    }

    Resource buffer(UINT bytes, D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES initial) {
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Width = bytes;
        desc.Height = desc.DepthOrArraySize = desc.MipLevels = 1;
        desc.SampleDesc.Count = 1;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        return allocate(desc, heap, initial);
    }

    Resource texture(DXGI_FORMAT fmt, UINT samples, D3D12_RESOURCE_STATES initial) {
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = desc.Height = side;
        desc.DepthOrArraySize = desc.MipLevels = 1;
        desc.Format = fmt;
        desc.SampleDesc.Count = samples;
        if (initial == D3D12_RESOURCE_STATE_RENDER_TARGET)
            desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        return allocate(desc, D3D12_HEAP_TYPE_DEFAULT, initial);
    }

    Surface& surface(DXGI_FORMAT fmt, UINT samples) {
        for (auto& slot : surfaces)
            if (slot.fmt == fmt && slot.samples == samples) return slot;
        Surface fresh{fmt, samples, texture(fmt, samples, D3D12_RESOURCE_STATE_RENDER_TARGET), {}};
        if (samples > 1) fresh.resolved = texture(fmt, 1, D3D12_RESOURCE_STATE_RESOLVE_DEST);
        surfaces.push_back(std::move(fresh));
        return surfaces.back();
    }

    static D3D12_TEXTURE_COPY_LOCATION subresource(ID3D12Resource* tex) {
        D3D12_TEXTURE_COPY_LOCATION view{};
        view.pResource = tex;
        view.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        view.SubresourceIndex = 0;
        return view;
    }

    static D3D12_TEXTURE_COPY_LOCATION placed(ID3D12Resource* buf, DXGI_FORMAT fmt,
                                              UINT offset, UINT pitch) {
        D3D12_TEXTURE_COPY_LOCATION view{};
        view.pResource = buf;
        view.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        view.PlacedFootprint.Offset = offset;
        view.PlacedFootprint.Footprint = {fmt, side, side, 1, pitch};
        return view;
    }

    void change(ID3D12Resource* resource, D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to) {
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {resource, 0, from, to};
        list->ResourceBarrier(1, &barrier);
    }

    void submit() {
        require_ok("AA close", list->Close());
        ID3D12CommandList* commands[]{list.Get()};
        queue->ExecuteCommandLists(1, commands);
        const UINT64 next = ++completed;
        require_ok("AA signal", queue->Signal(fence.Get(), next));
        require_ok("AA event", fence->SetEventOnCompletion(next, event.get()));
        if (WaitForSingleObject(event.get(), 15000) != WAIT_OBJECT_0)
            throw std::runtime_error("AA WARP wait failed or timed out");
        require_ok("AA device", device->GetDeviceRemovedReason());
        if (fence->GetCompletedValue() != next) throw std::runtime_error("AA incomplete submission");
    }

    void inputs(bool alternate) {
        upload = buffer(imageStart + side * inputPitch, D3D12_HEAP_TYPE_UPLOAD,
                        D3D12_RESOURCE_STATE_GENERIC_READ);
        readback = buffer(side * side * 8, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        source = texture(DXGI_FORMAT_R8G8B8A8_UNORM, 1, D3D12_RESOURCE_STATE_COPY_DEST);

        // b0 = Uber's invert branch, b1 = identity. Both remain immutable.
        // Clockwise triangle in viewport coordinates, with untouched corners.
        const UINT shaderType = 3;
        const float identity[16]{1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1};
        const float colors[3][7]{
            {-0.875f,-0.875f,0.5f,1, 1,0,0},
            { 0.000f, 0.875f,0.5f,1, 0,1,0},
            { 0.875f,-0.875f,0.5f,1, 0,0,1}
        };
        const float coords[3][6]{
            {-0.875f,-0.875f,0.5f,1, 0.06f,0.94f},
            { 0.000f, 0.875f,0.5f,1, 0.50f,0.06f},
            { 0.875f,-0.875f,0.5f,1, 0.94f,0.94f}
        };
        // Break alignment between sample centers and the 64x64 texel grid.
        // The original and alternate source use the same immutable pipeline states.
        const float skew[3][6]{
            {-0.875f,-0.875f,0.5f,1, 0.113f,0.947f},
            { 0.000f, 0.875f,0.5f,1, 0.351f,0.039f},
            { 0.875f,-0.875f,0.5f,1, 0.981f,0.663f}
        };
        std::array<unsigned char, imageStart + side * inputPitch> bytes{};
        std::memcpy(bytes.data(), &shaderType, sizeof(shaderType));
        std::memcpy(bytes.data()+256, identity, sizeof(identity));
        std::memcpy(bytes.data()+512, colors, sizeof(colors));
        std::memcpy(bytes.data()+768, alternate ? skew : coords, sizeof(coords));
        for (UINT y = 0; y < side; ++y) {
            for (UINT x = 0; x < side; ++x) {
                auto pixel = bytes.data() + imageStart + y*inputPitch + x*4;
                pixel[0] = static_cast<unsigned char>(13*x + 3*y);
                pixel[1] = static_cast<unsigned char>(5*x + 17*y);
                pixel[2] = static_cast<unsigned char>(((x/6) ^ (y/6)) & 1 ? 224 : 24);
                if (alternate) {
                    pixel[0] = static_cast<unsigned char>(x*73 + y*37 + x*y*19);
                    pixel[1] ^= static_cast<unsigned char>(x*43 + y*11);
                }
                pixel[3] = 255;
            }
        }
        void* addr = nullptr;
        const D3D12_RANGE none{0, 0};
        require_ok("AA upload map", upload->Map(0, &none, &addr));
        std::memcpy(addr, bytes.data(), bytes.size());
        upload->Unmap(0, nullptr);
        auto src = placed(upload.Get(), DXGI_FORMAT_R8G8B8A8_UNORM, imageStart, inputPitch);
        auto dst = subresource(source.Get());
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        change(source.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
        submit();
        device->CreateShaderResourceView(source.Get(), nullptr, views->GetCPUDescriptorHandleForHeapStart());
    }

public:
    Draw(ID3D12Device2* d, ID3D12RootSignature* root, bool alternate) : device(d), signature(root) {
        if (!d || !root) throw std::runtime_error("AA device or root missing");
        event.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
        if (!event) throw std::runtime_error("AA create event");
        D3D12_COMMAND_QUEUE_DESC q{};
        q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        require_ok("AA queue", device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)));
        require_ok("AA allocator", device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)));
        require_ok("AA list", device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
        require_ok("AA fence", device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        D3D12_DESCRIPTOR_HEAP_DESC heap{};
        heap.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        heap.NumDescriptors = 1;
        heap.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        require_ok("AA SRV", device->CreateDescriptorHeap(&heap, IID_PPV_ARGS(&views)));
        heap.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        heap.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
        require_ok("AA RTV", device->CreateDescriptorHeap(&heap, IID_PPV_ARGS(&outputs)));
        inputs(alternate);
    }

    std::vector<unsigned char> pixels(ID3D12PipelineState* state, unsigned effect,
                                      DXGI_FORMAT fmt, unsigned samples) {
        if (!state || effect > 10 || (samples != 1 && samples != 4) ||
            (fmt != DXGI_FORMAT_R8G8B8A8_UNORM && fmt != DXGI_FORMAT_R16G16B16A16_FLOAT &&
             fmt != DXGI_FORMAT_R10G10B10A2_UNORM && fmt != DXGI_FORMAT_B8G8R8A8_UNORM))
            throw std::runtime_error("AA unsupported draw");
        const UINT bpp = fmt == DXGI_FORMAT_R16G16B16A16_FLOAT ? 8u : 4u;
        const UINT pitch = side * bpp; // 256 or 512, no row padding.
        auto& slot = surface(fmt, samples);
        ID3D12Resource* rt = slot.target.Get();
        auto handle = outputs->GetCPUDescriptorHandleForHeapStart();
        device->CreateRenderTargetView(rt, nullptr, handle);
        require_ok("AA reset allocator", allocator->Reset());
        require_ok("AA reset list", list->Reset(allocator.Get(), state));
        list->SetGraphicsRootSignature(signature.Get());
        ID3D12DescriptorHeap* heaps[]{views.Get()};
        list->SetDescriptorHeaps(1, heaps);
        const auto address = upload->GetGPUVirtualAddress();
        list->SetGraphicsRootConstantBufferView(0, address);
        list->SetGraphicsRootConstantBufferView(1, address + 256);
        list->SetGraphicsRootDescriptorTable(2, views->GetGPUDescriptorHandleForHeapStart());
        const D3D12_VIEWPORT viewport{0, 0, static_cast<float>(side), static_cast<float>(side), 0, 1};
        const D3D12_RECT scissor{0, 0, side, side};
        list->RSSetViewports(1, &viewport);
        list->RSSetScissorRects(1, &scissor);
        const float clear[]{1, 0, 1, 0};
        list->OMSetRenderTargets(1, &handle, FALSE, nullptr);
        list->ClearRenderTargetView(handle, clear, 0, nullptr);
        list->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        const UINT stride = effect ? 24u : 28u;
        const D3D12_VERTEX_BUFFER_VIEW vb{address + (effect ? 768u : 512u), 3 * stride, stride};
        list->IASetVertexBuffers(0, 1, &vb);
        list->DrawInstanced(3, 1, 0, 0);

        ID3D12Resource* image = rt;
        if (samples == 4) {
            image = slot.resolved.Get();
            change(rt, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_RESOLVE_SOURCE);
            list->ResolveSubresource(image, 0, rt, 0, fmt);
            change(rt, D3D12_RESOURCE_STATE_RESOLVE_SOURCE, D3D12_RESOURCE_STATE_RENDER_TARGET);
            change(image, D3D12_RESOURCE_STATE_RESOLVE_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE);
        } else {
            change(rt, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_SOURCE);
        }
        auto src = subresource(image);
        auto dst = placed(readback.Get(), fmt, 0, pitch);
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        change(image, D3D12_RESOURCE_STATE_COPY_SOURCE, samples == 4 ?
               D3D12_RESOURCE_STATE_RESOLVE_DEST : D3D12_RESOURCE_STATE_RENDER_TARGET);
        submit();

        std::vector<unsigned char> bytes(side * pitch);
        void* addr = nullptr;
        const D3D12_RANGE range{0, bytes.size()}, none{0, 0};
        require_ok("AA read map", readback->Map(0, &range, &addr));
        std::memcpy(bytes.data(), addr, bytes.size());
        readback->Unmap(0, &none);
        UINT covered = 0;
        for (UINT i = 0; i < side * side; ++i)
            if (std::memcmp(bytes.data(), bytes.data()+i*bpp, bpp) != 0) ++covered;
        if (covered < 512 || covered > 2048)
            throw std::runtime_error("AA unexpected coverage or clear-only result");
        return bytes;
    }
};

} // namespace aa
