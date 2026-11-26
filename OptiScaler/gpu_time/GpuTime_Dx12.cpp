#include "pch.h"
#include "GpuTime_Dx12.h"

#include <include/d3dx/d3dx12.h>
#include <utility>
#include <misc/GpuOwnedObject103.h>

GpuTime_Dx12::GpuTime_Dx12(ID3D12Device* device)
{
    if (device == nullptr)
        return;

    // Independent physical slots keep optional timing from overwriting an
    // earlier recording's query or readback storage.
    for (auto& slot : _slots)
    {
        D3D12_QUERY_HEAP_DESC queryDesc {};
        queryDesc.Count = 2;
        queryDesc.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP;
        if (FAILED(CreateShaderOwned(&slot.query, [&] { return device->CreateQueryHeap(&queryDesc, IID_PPV_ARGS(&slot.query)); })))
            return;

        const auto desc = CD3DX12_RESOURCE_DESC::Buffer(2 * sizeof(UINT64));
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_READBACK;
        if (FAILED(CreateShaderOwned(&slot.readback, [&] { return device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc,
                                                   D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
                                                   IID_PPV_ARGS(&slot.readback)); })))
            return;
    }
    _device = device;
    _init = true;
}

GpuTime_Dx12::~GpuTime_Dx12()
{
    // Uses() owns every recorded use through Reset/final Release and all real
    // submissions. There is no wall-clock retirement policy here.
    for (auto& slot : _slots)
    {
        ReleaseShaderOwned(slot.query);
        ReleaseShaderOwned(slot.readback);
    }
}

void GpuTime_Dx12::Start(ID3D12GraphicsCommandList* cmdList)
{
    std::unique_lock lock(_mutex, std::try_to_lock);
    if (!lock || !_init || !cmdList || !_device || FAILED(_device->GetDeviceRemovedReason()))
        return;
    const auto list = reinterpret_cast<std::uintptr_t>(cmdList);
    auto& uses = FrameLifecycle::Dx12::Uses();
    const auto generation = uses.Generation(list);
    if (!generation)
        return;
    for (const auto& slot : _slots)
        if (slot.active && slot.list == list)
            return;

    for (int offset = 1; offset <= QUERY_BUFFER_COUNT; ++offset)
    {
        const int index = (_currentFrameIndex + offset) % QUERY_BUFFER_COUNT;
        auto& slot = _slots[index];
        if (slot.active || !uses.CanReuse(slot.query) || !uses.CanReuse(slot.readback) ||
            !uses.KeepBatch(list, generation, {slot.query, slot.readback}, {}, {slot.query, slot.readback}))
            continue;
        slot.recording = uses.CaptureRecording(list, generation);
        if (!slot.recording)
            continue;
        _currentFrameIndex = index;
        slot.list = list;
        slot.generation = generation;
        slot.active = true;
        slot.trigger = false;
        cmdList->EndQuery(slot.query, D3D12_QUERY_TYPE_TIMESTAMP, 0);
        return;
    }
    // Timing is optional. A busy or unobserved slot never blocks the shader.
}

void GpuTime_Dx12::End(ID3D12GraphicsCommandList* cmdList)
{
    std::unique_lock lock(_mutex, std::try_to_lock);
    if (!lock || !_init || !cmdList)
        return;
    const auto list = reinterpret_cast<std::uintptr_t>(cmdList);
    const auto generation = FrameLifecycle::Dx12::Uses().Generation(list);
    for (auto& slot : _slots)
    {
        if (!slot.active || slot.list != list)
            continue;
        slot.active = false;
        if (!generation || slot.generation != generation || FAILED(_device->GetDeviceRemovedReason()))
            return;
        cmdList->EndQuery(slot.query, D3D12_QUERY_TYPE_TIMESTAMP, 1);
        cmdList->ResolveQueryData(slot.query, D3D12_QUERY_TYPE_TIMESTAMP, 0, 2, slot.readback, 0);
        slot.trigger = true;
        return;
    }
}

std::optional<double> GpuTime_Dx12::ReadGpuTime(ID3D12CommandQueue* commandQueue)
{
    std::unique_lock lock(_mutex, std::try_to_lock);
    if (!lock || !_init || !commandQueue || !_device || FAILED(_device->GetDeviceRemovedReason()))
        return std::nullopt;
    auto& uses = FrameLifecycle::Dx12::Uses();
    for (int offset = 1; offset <= QUERY_BUFFER_COUNT; ++offset)
    {
        auto& slot = _slots[(_currentFrameIndex + offset) % QUERY_BUFFER_COUNT];
        // CPU reads are safe only after future replays have been revoked and
        // all submitted writes completed. A frame count is not that proof.
        if (!slot.trigger || slot.active || !uses.CompletedExecution(slot.recording) ||
            !uses.CanReuse(slot.query) || !uses.CanReuse(slot.readback))
            continue;
        // A replay on another queue can use a different timestamp clock. The
        // actual single submission supplies its queue; the caller's current
        // queue is not evidence that it executed this recording.
        const auto execution = uses.SingleExecutionPoint(slot.recording);
        if (!execution || !execution->Queue())
            continue;
        UINT64 frequency = 0;
        if (FAILED(execution->Queue()->GetTimestampFrequency(&frequency)) || frequency == 0)
            return std::nullopt;
        UINT64* data = nullptr;
        const D3D12_RANGE readRange {0, 2 * sizeof(UINT64)};
        if (FAILED(slot.readback->Map(0, &readRange, reinterpret_cast<void**>(&data))) || !data)
            return std::nullopt;
        const UINT64 start = data[0], end = data[1];
        const D3D12_RANGE noWrite {0, 0};
        slot.readback->Unmap(0, &noWrite);
        slot.trigger = false;
        if (end < start)
            return std::nullopt;
        return (end - start) / static_cast<double>(frequency) * 1000.0;
    }
    return std::nullopt;
}
