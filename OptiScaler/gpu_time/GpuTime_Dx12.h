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
    int _currentFrameIndex = 0;
    bool _init = false;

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
