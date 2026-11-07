#pragma once
#include "GpuTimingPlan.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <array>
#include <cmath>
#include <optional>

namespace Lemmylevni::Telemetry
{
// Final-image host timer. Every list is submitted exactly once by its owning
// Context, on one queue, or actually reset without submission. NR may span a
// producer and consumer separated by Mochizuki's Vulkan work. A partial BEGIN
// has no duration, but still needs a real submission fence before query reuse.
class GpuStageTimer final
{
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<IUnknown> deviceIdentity;
    Microsoft::WRL::ComPtr<ID3D12QueryHeap> heap;
    Microsoft::WRL::ComPtr<ID3D12Resource> readback;
    Microsoft::WRL::ComPtr<ID3D12Fence> fence;
    std::array<StageRange, 2> ranges{};
    UINT64 serial = 0, pending = 0, frequency = 0;
    unsigned validSamples = 0;
    double submittedAt = 0, sampleAt = 0;
    bool failed = false;

    template<class T> bool SameDevice(T* object) const
    {
        Microsoft::WRL::ComPtr<ID3D12Device> owner;
        Microsoft::WRL::ComPtr<IUnknown> identity;
        return object && deviceIdentity && SUCCEEDED(object->GetDevice(IID_PPV_ARGS(&owner))) &&
               SUCCEEDED(owner.As(&identity)) && identity.Get() == deviceIdentity.Get();
    }
  public:
    using Samples = std::array<std::optional<double>, 2>;
    ~GpuStageTimer()
    {
        // The owner normally drains its queue before destruction. Error paths
        // without completion proof retain these bounded references until exit.
        const auto complete = fence ? fence->GetCompletedValue() : 0;
        const bool retired = pending && complete != UINT64_MAX && complete >= pending;
        if (HasRecordedWork(ranges) && (!retired || failed))
        {heap.Detach(); readback.Detach(); fence.Detach(); device.Detach(); deviceIdentity.Detach();}
    }
    bool Init(ID3D12Device* owner)
    {
        if (failed || !owner) return false;
        if (heap && readback && fence) return true;
        device = owner;
        if (FAILED(owner->QueryInterface(IID_PPV_ARGS(&deviceIdentity)))) {failed = true; return false;}
        D3D12_QUERY_HEAP_DESC q{}; q.Count = 4; q.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP;
        D3D12_HEAP_PROPERTIES h{}; h.Type = D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC r{}; r.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        r.Width = 4 * sizeof(UINT64); r.Height = 1; r.DepthOrArraySize = 1; r.MipLevels = 1;
        r.SampleDesc.Count = 1; r.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(owner->CreateQueryHeap(&q, IID_PPV_ARGS(&heap))) ||
            FAILED(owner->CreateCommittedResource(&h, D3D12_HEAP_FLAG_NONE, &r,
                D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&readback))) ||
            FAILED(owner->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
        {failed = true; return false;}
        return true;
    }
    // 0: complete NR interval (warp/network/unwarp); 1: optical-flow interval.
    bool Begin(unsigned stage, ID3D12GraphicsCommandList* list)
    {
        if (failed || !heap || pending || !list || stage >= ranges.size() || ranges[stage].begin ||
            AnyDiscarded(ranges) || !SameDevice(list) || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT) return false;
        ranges[stage].begin = reinterpret_cast<std::uintptr_t>(list);
        list->EndQuery(heap.Get(), D3D12_QUERY_TYPE_TIMESTAMP, stage * 2);
        return true;
    }
    void End(unsigned stage, ID3D12GraphicsCommandList* list)
    {
        if (failed || pending || stage >= ranges.size() || !ranges[stage].begin || ranges[stage].end ||
            AnyDiscarded(ranges) || !SameDevice(list) || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT) return;
        ranges[stage].end = reinterpret_cast<std::uintptr_t>(list);
        list->EndQuery(heap.Get(), D3D12_QUERY_TYPE_TIMESTAMP, stage * 2 + 1);
        list->ResolveQueryData(heap.Get(), D3D12_QUERY_TYPE_TIMESTAMP, stage * 2, 2,
                              readback.Get(), stage * 2 * sizeof(UINT64));
    }
    // AFTER these ordered lists were actually submitted on this queue. Wrong,
    // missing or reversed lists and Signal failure stop queries permanently.
    bool Submitted(ID3D12CommandQueue* queue, UINT count, ID3D12CommandList* const* lists,
                   double observationTime)
    {
        if (failed || pending || !HasRecordedWork(ranges)) return false;
        if (!queue || !lists || !count || count > 64 || !SameDevice(queue) ||
            queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            !TimingFinite(observationTime) || observationTime < 0)
        {failed = true; return false;}
        std::array<std::uintptr_t, 64> actual{};
        for (UINT i = 0; i < count; ++i) actual[i] = reinterpret_cast<std::uintptr_t>(lists[i]);
        const auto plan = ValidateSubmission(ranges, actual.data(), count);
        if (!plan.safe || serial >= UINT64_MAX - 1 ||
            FAILED(queue->GetTimestampFrequency(&frequency)) || !frequency ||
            FAILED(queue->Signal(fence.Get(), ++serial)))
        {failed = true; return false;}
        validSamples = plan.samples;
        submittedAt = observationTime;
        pending = serial;
        return true;
    }
    // Evidence about one successful Reset; it cannot clear already submitted queries.
    void Discarded(ID3D12CommandList* list, bool succeeded)
    {
        if (pending || failed || !list || !succeeded) return;
        MarkDiscarded(ranges, reinterpret_cast<std::uintptr_t>(list), true);
        if (AllDiscarded(ranges)) ranges = {};
    }
    Samples Poll()
    {
        Samples values{};
        if (failed || !pending || !fence) return values;
        const auto complete = fence->GetCompletedValue();
        if (complete == UINT64_MAX) {failed = true; return values;}
        if (complete < pending) return values;
        UINT64* timestamps = nullptr;
        D3D12_RANGE read{0, 4 * sizeof(UINT64)};
        if (SUCCEEDED(readback->Map(0, &read, reinterpret_cast<void**>(&timestamps))) && timestamps)
        {
            for (unsigned stage = 0; stage < ranges.size(); ++stage)
            {
                if (!(validSamples & (1u << stage))) continue;
                const auto begin = timestamps[stage * 2], end = timestamps[stage * 2 + 1];
                if (end >= begin && frequency)
                {
                    const double ms = double(end - begin) * 1000.0 / double(frequency);
                    if (TimingFinite(ms) && ms <= 10000) values[stage] = ms;
                }
            }
            D3D12_RANGE written{0, 0}; readback->Unmap(0, &written);
        }
        sampleAt = submittedAt;
        pending = 0; validSamples = 0; ranges = {};
        return values;
    }
    // Re-enabling the panel must not refresh the timestamp of an old submission.
    double SampleTime() const {return sampleAt;}
};
} // namespace Lemmylevni::Telemetry
