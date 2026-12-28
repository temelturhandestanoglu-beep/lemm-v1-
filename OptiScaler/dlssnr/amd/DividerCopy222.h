#pragma once
#include "Divider222.h"
#include <d3d12.h>
#include <wrl/client.h>

namespace Divider222
{
// Only called after SubmitOwnLists has executed the consumer. No sampling, conversions,
// model calls or new textures. Use the existing frame allocator and its completion fence.
struct Copy
{
    Microsoft::WRL::ComPtr<ID3D12GraphicsCommandList> list;

    bool Submit(ID3D12Device* device, ID3D12CommandAllocator* allocator, ID3D12CommandQueue* queue,
                ID3D12Resource* original, ID3D12Resource* shown, D3D12_RESOURCE_STATES arrival,
                unsigned width, unsigned height, unsigned position) noexcept
    {
        if (!original || !shown || original == shown || !width || !height)
            return false;
        const auto a = original->GetDesc(), b = shown->GetDesc();
        if (a.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || a.Dimension != b.Dimension ||
            a.Format != b.Format || a.Width != width || b.Width != width || a.Height != height || b.Height != height ||
            a.SampleDesc.Count != 1 || b.SampleDesc.Count != 1 || a.MipLevels != 1 || b.MipLevels != 1 ||
            a.DepthOrArraySize != 1 || b.DepthOrArraySize != 1)
            return false;
        const unsigned cut = Columns(width, position);
        if (!cut)
            return true;
        if (!list)
        {
            if (FAILED(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator, nullptr,
                                                 IID_PPV_ARGS(&list))))
                return false;
        }
        else if (FAILED(list->Reset(allocator, nullptr)))
        {
            list.Reset();
            return false;
        }

        D3D12_RESOURCE_BARRIER barriers[2] {};
        barriers[0].Transition = { original, 0, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE };
        barriers[1].Transition = { shown, 0, arrival, D3D12_RESOURCE_STATE_COPY_DEST };
        list->ResourceBarrier(2, barriers);
        D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
        dst.pResource = shown;
        src.pResource = original;
        dst.Type = src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        const D3D12_BOX region { 0, 0, 0, cut, height, 1 };
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, &region);
        for (auto& barrier : barriers)
            std::swap(barrier.Transition.StateBefore, barrier.Transition.StateAfter);
        list->ResourceBarrier(2, barriers);
        if (FAILED(list->Close()))
        {
            list.Reset();
            return false;
        }
        ID3D12CommandList* work[] = { list.Get() };
        queue->ExecuteCommandLists(1, work);
        return true;
    }
};
} // namespace Divider222
