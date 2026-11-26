#pragma once
#include "SysUtils.h"
#include <d3d12.h>
#include <misc/PresentDrawResources.h>
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <mutex>

class GpuTime_Dx12
{
    static constexpr int QUERY_BUFFER_COUNT = 3;

    struct Slot
    {
        ID3D12QueryHeap* query = nullptr;
        ID3D12Resource* readback = nullptr;
        std::uintptr_t list = 0;
        std::uint64_t generation = 0;
        FrameLifecycle::Dx12::RecordingUse103 recording;
        bool active = false, trigger = false;
    };
    std::array<Slot, QUERY_BUFFER_COUNT> _slots {};
    Microsoft::WRL::ComPtr<ID3D12Device> _device;
    std::mutex _mutex;

    int _currentFrameIndex = 0;
    bool _init = false;

  public:
    GpuTime_Dx12(ID3D12Device* device);
    ~GpuTime_Dx12();

    void KeepResources(PresentDrawResources& resources) const
    {
        for (const auto& slot : _slots)
        {
            resources.Keep(slot.query);
            resources.Keep(slot.readback);
        }
    }

    void Start(ID3D12GraphicsCommandList* cmdList);
    void End(ID3D12GraphicsCommandList* cmdList);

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
