#pragma once
#include "SysUtils.h"
#include <d3d12.h>

class GpuTime_Dx12
{
    static constexpr int QUERY_BUFFER_COUNT = 3;

    ID3D12QueryHeap* _queryHeap = nullptr;
    ID3D12Resource* _readbackBuffer = nullptr;
    std::array<bool, QUERY_BUFFER_COUNT> _trigger {};

    std::array<UINT64, QUERY_BUFFER_COUNT> _tickets {};
    // 2.1.15: per slot, the caller's fence (not referenced: the caller's own fence outlives this object) and the value
    // it signals on the same queue after the list holding that slot's End. A matching ticket alone does not show that
    // the GPU ran the list: the readback may still hold the previous round's stamps.
    std::array<ID3D12Fence*, QUERY_BUFFER_COUNT> _fences {};
    std::array<UINT64, QUERY_BUFFER_COUNT> _fenceValues {};
    int _currentFrameIndex = 0;
    bool _init = false;

  public:
    enum class Completion
    {
        Unknown, // the caller gave no fence: as before 2.1.15
        Done,    // the covering fence had completed: the stamps are that list's
        Pending, // it had not: the value read may be an older round's, kept out of the log's samples
        Missing  // a caller that covers every submission gave none for this slot: its list was never submitted
    };
    struct Counters
    {
        UINT64 reads = 0, done = 0, pending = 0, missing = 0, unknown = 0;
    };

  private:
    Completion _lastCompletion = Completion::Unknown;
    bool _coversAll = false;
    Counters _counters {};

  public:
    GpuTime_Dx12(ID3D12Device* device);
    ~GpuTime_Dx12();

    void Start(ID3D12GraphicsCommandList* cmdList);
    void End(ID3D12GraphicsCommandList* cmdList);

    // ReadGpuTime uses the next slot, not the last Start. Never issue another query for tracing.
    void StartTagged(ID3D12GraphicsCommandList* cmdList, UINT64 ticket)
    {
        Start(cmdList);
        _tickets[_currentFrameIndex] = ticket;
    }
    UINT64 ReadTicket() const { return _tickets[(_currentFrameIndex + 1) % QUERY_BUFFER_COUNT]; }

    std::optional<double> ReadGpuTime(ID3D12CommandQueue* commandQueue);

    // 2.1.15: after the caller signals `fence` with `value` on the queue that ran the last End's list. Never waits.
    void Covered(ID3D12Fence* fence, UINT64 value)
    {
        _fences[_currentFrameIndex] = fence;
        _fenceValues[_currentFrameIndex] = value;
    }
    // The caller calls Covered after every submission: a slot without a fence was never submitted.
    void CoversEverySubmission() { _coversAll = true; }
    // How the slot the last ReadGpuTime read stood. ReadGpuTime's value itself is unchanged.
    Completion LastCompletion() const { return _lastCompletion; }
    const Counters& ReadCounters() const { return _counters; }
};

class ScopedGpuTime_Dx12
{
    GpuTime_Dx12* _gpuTime;
    ID3D12GraphicsCommandList* _cmdList;

  public:
    ScopedGpuTime_Dx12(GpuTime_Dx12* gpuTime, ID3D12GraphicsCommandList* cmdList) : _gpuTime(gpuTime), _cmdList(cmdList)
    {
        if (_gpuTime && _cmdList)
            _gpuTime->Start(_cmdList);
    }

    ~ScopedGpuTime_Dx12()
    {
        if (_gpuTime && _cmdList)
            _gpuTime->End(_cmdList);
    }
};
