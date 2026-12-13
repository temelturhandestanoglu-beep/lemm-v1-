// GPL-3.0. Two timestamps on the existing direct list. Results are consumed only
// after the owner's normal frame fence has already completed.
#pragma once
#include "MotionBudget.h"
#include <d3d12.h>
#include <wrl/client.h>

namespace LemmyMotion
{
class Timer
{
    Microsoft::WRL::ComPtr<ID3D12QueryHeap> times;
    Microsoft::WRL::ComPtr<ID3D12Resource> data;
    UINT64 frequency = 0;
    bool pending = false, valid = false;

  public:
    bool Init(ID3D12Device* device, ID3D12CommandQueue* queue)
    {
        D3D12_QUERY_HEAP_DESC hd { D3D12_QUERY_HEAP_TYPE_TIMESTAMP, 2, 0 };
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Width = 2 * sizeof(UINT64) + sizeof(UINT);
        desc.Height = desc.MipLevels = desc.DepthOrArraySize = desc.SampleDesc.Count = 1;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        return queue && queue->GetDesc().Type == D3D12_COMMAND_LIST_TYPE_DIRECT &&
               SUCCEEDED(queue->GetTimestampFrequency(&frequency)) && frequency &&
               SUCCEEDED(device->CreateQueryHeap(&hd, IID_PPV_ARGS(&times))) &&
               SUCCEEDED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc,
                                                         D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&data)));
    }

    void Begin(ID3D12GraphicsCommandList* list) { list->EndQuery(times.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 0); }
    void End(ID3D12GraphicsCommandList* list, ID3D12Resource* count = nullptr)
    {
        list->EndQuery(times.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 1);
        list->ResolveQueryData(times.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 0, 2, data.Get(), 0);
        if (count)
            list->CopyBufferRegion(data.Get(), 16, count, 0, sizeof(UINT));
        pending = true;
    }

    bool Pending() const { return pending; }
    bool Consume(Budget& budget, double* ms = nullptr, UINT* changed = nullptr)
    {
        if (!pending)
            return !budget.suspended;
        pending = false;
        valid = false;
        const D3D12_RANGE read { 0, 2 * sizeof(UINT64) + (changed ? sizeof(UINT) : 0) };
        const D3D12_RANGE none { 0, 0 };
        void* p = nullptr;
        if (FAILED(data->Map(0, &read, &p)))
            return budget.Accept(0, 0, 0);
        const auto ticks = static_cast<const UINT64*>(p);
        valid = ticks[1] > ticks[0];
        if (ms)
            *ms = valid ? double(ticks[1] - ticks[0]) * 1000. / double(frequency) : 0.;
        if (changed)
            *changed = static_cast<const UINT*>(p)[4];
        const bool ok = budget.Accept(ticks[0], ticks[1], frequency);
        data->Unmap(0, &none);
        return ok;
    }
    bool Ready() const { return times && data && frequency; }
    bool Valid() const { return valid; }
    void Forget() { pending = false; }
};
} // namespace LemmyMotion
