#include "pch.h"
#include "GpuTime_Dx12.h"

#include <State.h>
#include <misc/DeferredRelease.h>

#include <include/d3dx/d3dx12.h>

GpuTime_Dx12::GpuTime_Dx12(ID3D12Device* device)
{
    if (device == nullptr)
    {
        LOG_ERROR("GpuTime_Dx12 created with nullptr device");
        return;
    }

    // Create query heap for Start and End timestamps per buffer
    D3D12_QUERY_HEAP_DESC queryHeapDesc = {};
    queryHeapDesc.Count = QUERY_BUFFER_COUNT * 2;
    queryHeapDesc.NodeMask = 0;
    queryHeapDesc.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP;

    auto result = device->CreateQueryHeap(&queryHeapDesc, IID_PPV_ARGS(&_queryHeap));

    if (result != S_OK)
    {
        LOG_ERROR("CreateQueryHeap error: {:X}", (UINT) result);
        return;
    }

    // Create a readback buffer large enough for all frames
    D3D12_RESOURCE_DESC bufferDesc = CD3DX12_RESOURCE_DESC::Buffer(QUERY_BUFFER_COUNT * 2 * sizeof(UINT64));
    D3D12_HEAP_PROPERTIES heapProps = {};
    heapProps.Type = D3D12_HEAP_TYPE_READBACK;

    result = device->CreateCommittedResource(&heapProps, D3D12_HEAP_FLAG_NONE, &bufferDesc,
                                             D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&_readbackBuffer));

    if (result != S_OK)
    {
        LOG_ERROR("CreateCommittedResource error: {:X}", (UINT) result);
        return;
    }

    _init = true;
}

GpuTime_Dx12::~GpuTime_Dx12()
{
    DeferredRelease::Release(_queryHeap);
    DeferredRelease::Release(_readbackBuffer);
}

void GpuTime_Dx12::Start(ID3D12GraphicsCommandList* cmdList)
{
    if (_init && _queryHeap != nullptr)
    {
        _currentFrameIndex = (_currentFrameIndex + 1) % QUERY_BUFFER_COUNT;
        _fences[_currentFrameIndex] = nullptr; // the slot's last round is over

        cmdList->EndQuery(_queryHeap, D3D12_QUERY_TYPE_TIMESTAMP, _currentFrameIndex * 2);
    }
}

void GpuTime_Dx12::End(ID3D12GraphicsCommandList* cmdList)
{
    if (_init && _queryHeap != nullptr)
    {
        cmdList->EndQuery(_queryHeap, D3D12_QUERY_TYPE_TIMESTAMP, _currentFrameIndex * 2 + 1);

        cmdList->ResolveQueryData(_queryHeap, D3D12_QUERY_TYPE_TIMESTAMP, _currentFrameIndex * 2, 2, _readbackBuffer,
                                  _currentFrameIndex * 2 * sizeof(UINT64));

        _trigger[_currentFrameIndex] = true;
    }
}

std::optional<double> GpuTime_Dx12::ReadGpuTime(ID3D12CommandQueue* commandQueue)
{
    std::optional<double> elapsedTimeMs = std::nullopt;

    if (!_init || _queryHeap == nullptr || _readbackBuffer == nullptr)
        return elapsedTimeMs;

    // Try to read the previous frame's timestamps
    uint32_t previousFrameIndex = (_currentFrameIndex + 1) % QUERY_BUFFER_COUNT;

    if (!_trigger[previousFrameIndex])
        return elapsedTimeMs;

    _trigger[previousFrameIndex] = false;

    // 2.1.15: whether the list holding this slot's End had run. A non-blocking read of the caller's fence.
    _lastCompletion = _coversAll ? Completion::Missing : Completion::Unknown;
    if (ID3D12Fence* fence = _fences[previousFrameIndex])
        _lastCompletion =
            fence->GetCompletedValue() >= _fenceValues[previousFrameIndex] ? Completion::Done : Completion::Pending;
    _fences[previousFrameIndex] = nullptr;
    ++_counters.reads;
    ++(_lastCompletion == Completion::Done      ? _counters.done
       : _lastCompletion == Completion::Pending ? _counters.pending
       : _lastCompletion == Completion::Missing ? _counters.missing
                                                : _counters.unknown);

    // A failed map must not be unmapped. A failed clock query provides no usable sample.
    UINT64* timestampData {};
    D3D12_RANGE readRange = { previousFrameIndex * 2 * sizeof(UINT64), (previousFrameIndex * 2 + 2) * sizeof(UINT64) };
    if (FAILED(_readbackBuffer->Map(0, &readRange, reinterpret_cast<void**>(&timestampData))))
        return elapsedTimeMs;

    D3D12_RANGE writeRange = { 0, 0 };
    if (timestampData && commandQueue)
    {
        const UINT64 startTime = timestampData[previousFrameIndex * 2];
        const UINT64 endTime = timestampData[previousFrameIndex * 2 + 1];
        UINT64 gpuFrequency = 0;
        if (endTime >= startTime && SUCCEEDED(commandQueue->GetTimestampFrequency(&gpuFrequency)) && gpuFrequency)
            elapsedTimeMs = (endTime - startTime) / static_cast<double>(gpuFrequency) * 1000.0;
    }
    _readbackBuffer->Unmap(0, &writeRange);
    return elapsedTimeMs;
}
